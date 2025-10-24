import asyncio
import json
import logging
from pathlib import Path

from tqdm.asyncio import tqdm_asyncio

from yuketang_collector.api import YuketangAPI
from yuketang_collector.util import wrap_with_async_ctx


async def main() -> None:
    with open("config.json", "r", encoding="utf-8") as f:
        config = json.load(f)

    api = YuketangAPI()
    api.session.headers.update({"User-Agent": config["user_agent"]})
    api.set_cookies(load_cookies())

    classroom_id = config["classroom_id"]

    try:
        activities = await api.get_activities_teacher_all(classroom_id, actype=5)
        logging.info("Fetched %d activities", len(activities))

        for activity in activities:
            await process_quiz(api, activity, classroom_id, config)

    finally:
        await api.close()


def load_cookies() -> dict[str, str]:
    import browser_cookie3

    cookies = browser_cookie3.firefox(domain_name="pro.yuketang.cn")
    return {cookie.name: cookie.value for cookie in cookies if cookie.value}


async def process_quiz(
    api: YuketangAPI, quiz: dict, classroom_id: int, config: dict
) -> None:
    quiz_id = int(quiz["courseware_id"])
    problems = await api.get_quiz_problems(classroom_id, quiz_id)
    logging.info("Quiz #%d '%s' has %d problems", quiz_id, quiz["title"], len(problems))

    problem = problems[-1]
    problem_id = problem["problem_id"]

    if problem["problem_score"] != 0.0:
        logging.info(
            "Last problem #%d has non-zero score %f, skipping",
            problem_id,
            problem["problem_score"],
        )
        return

    problem_results = await api.get_quiz_problem_results(
        classroom_id, problem_id, status=0
    )
    filtered_results = [
        result
        for result in problem_results
        if result["text_num"] >= 5 or result["pic_num"] > 0
    ]
    logging.info(
        "Last problem #%d has %d/%d non-empty results (%.1f%%)",
        problem_id,
        len(filtered_results),
        len(problem_results),
        (len(filtered_results) / len(problem_results) * 100 if problem_results else 0),
    )

    save_dir = Path("results", f"{classroom_id}_{quiz_id}")
    save_dir.mkdir(parents=True, exist_ok=True)
    logging.info("Saving results to %s", save_dir)

    semaphore = asyncio.Semaphore(config.get("max_concurrent_requests", 8))
    wrapped_process = wrap_with_async_ctx(semaphore, process_problem_result)
    tasks = [
        wrapped_process(api, result, classroom_id, problem_id, save_dir)
        for result in filtered_results
    ]
    await tqdm_asyncio.gather(*tasks, desc=f"Processing quiz #{quiz_id}", unit="result")


async def process_problem_result(
    api: YuketangAPI, result: dict, classroom_id: int, problem_id: int, save_dir: Path
) -> None:
    user_name = "+".join(
        f"{user['school_number']}_{user['name']}" for user in result["users"]
    )
    result_id = int(result["problem_result_id"])

    try:
        detail = await api.get_quiz_problem_result_detail(
            classroom_id, problem_id, result_id
        )
    except Exception:
        logging.exception(
            "Failed to fetch detail for result #%s user %s", result_id, user_name
        )
        return

    answer_content = detail.get("answer_content")
    if not answer_content:
        logging.warning(
            "Empty answer content for result #%s user %s", result_id, user_name
        )
        return

    with open(save_dir / f"{user_name}.json", "w", encoding="utf-8") as f:
        json.dump(detail, f, ensure_ascii=False, indent=2)

    for idx, pic in enumerate(answer_content["pics"], start=1):
        pic_url = pic["pic"]

        try:
            response = await api.session.get(pic_url)
            response.raise_for_status()

            ext = pic_url.rsplit(".", 1)[-1].lower()
            with open(save_dir / f"{user_name}_{idx}.{ext}", "wb") as f:
                f.write(await response.read())

        except Exception:
            logging.exception(
                "Failed to download pic %s for result #%s user %s",
                pic_url,
                result_id,
                user_name,
            )


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
    )
    asyncio.run(main())
