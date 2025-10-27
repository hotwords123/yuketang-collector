from collections.abc import Mapping
from urllib.parse import urlencode

import aiohttp

HEADER_COOKIE_MAPPING: list[tuple[str, str]] = [
    ("university-id", "university_id"),
    ("uv-id", "uv_id"),
    ("X-CSRFToken", "csrftoken"),
]


class APIError(Exception):
    pass


class YuketangAPI:
    def __init__(self) -> None:
        self.session = aiohttp.ClientSession()
        self.session.headers.update(
            {
                "Xt-Agent": "web",
                "X-Client": "web",
                "xtbz": "ykt",
            }
        )

    async def close(self) -> None:
        await self.session.close()

    def set_cookies(self, cookies: Mapping[str, str]) -> None:
        self.session.cookie_jar.update_cookies(cookies)
        self.session.headers.update(
            (header, cookies[name])
            for header, name in HEADER_COOKIE_MAPPING
            if name in cookies
        )

    async def get_activities_teacher(
        self,
        classroom_id: int,
        actype: int = -1,
        prev_id: int = -1,
        offset: int = 20,
        sort: int = -1,
    ) -> tuple[list[dict], int]:
        params = {
            "actype": actype,
            "prev_id": prev_id,
            "offset": offset,
            "sort": sort,
        }
        url = f"https://pro.yuketang.cn/v2/api/web/logs/teach/{classroom_id}?{urlencode(params)}"
        headers = {
            "Accept": "application/json, text/plain, */*",
            "classroom-id": str(classroom_id),
        }

        async with self.session.get(url, headers=headers) as response:
            response.raise_for_status()
            data = await response.json()

        if data.get("errcode") != 0:
            raise APIError(data.get("errmsg", "Unknown error"))

        return data["data"]["activities"], data["data"]["prev_id"]

    async def get_activities_teacher_all(
        self, classroom_id: int, actype: int = -1, offset: int = 20, sort: int = -1
    ) -> list[dict]:
        results: list[dict] = []
        prev_id = -1

        while True:
            activities, prev_id = await self.get_activities_teacher(
                classroom_id, actype=actype, prev_id=prev_id, offset=offset, sort=sort
            )
            if not activities:
                break
            results.extend(activities)

        return results

    async def get_quiz_problems(
        self, classroom_id: int, quiz_id: int, query_mode: int = 1
    ) -> list[dict]:
        params = {
            "classroom_id": classroom_id,
            "quiz_id": quiz_id,
            "query_mode": query_mode,
        }
        url = f"https://pro.yuketang.cn/v/quiz/new_get_subj_problem_list/?{urlencode(params)}"
        headers = {
            "Accept": "application/json, text/plain, */*",
            "classroom-id": str(classroom_id),
        }

        async with self.session.get(url, headers=headers) as response:
            response.raise_for_status()
            data = await response.json()

        if data.get("success") is not True:
            raise APIError(data.get("msg", "Unknown error"))

        return data["data"]["problem_list"]

    async def get_quiz_problem_results(
        self, classroom_id: int, problem_id: int, status: int = 0
    ) -> list[dict]:
        params = {
            "classroom_id": classroom_id,
            "quiz_problem_id": problem_id,
            "status": status,
        }
        url = f"https://pro.yuketang.cn/v/quiz/new_get_subj_problem_result_list/?{urlencode(params)}"
        headers = {
            "Accept": "application/json, text/plain, */*",
            "classroom-id": str(classroom_id),
        }

        async with self.session.get(url, headers=headers) as response:
            response.raise_for_status()
            data = await response.json()

        if data.get("success") is not True:
            raise APIError(data.get("msg", "Unknown error"))

        return data["data"]

    async def get_quiz_problem_result_detail(
        self, classroom_id: int, problem_id: int, result_id: int
    ) -> dict:
        params = {
            "classroom_id": classroom_id,
            "quiz_problem_id": problem_id,
            "quiz_problem_result_id": result_id,
        }
        url = f"https://pro.yuketang.cn/v/quiz/new_get_subj_problem_result_detail/?{urlencode(params)}"
        headers = {
            "Accept": "application/json, text/plain, */*",
            "classroom-id": str(classroom_id),
        }

        async with self.session.get(url, headers=headers) as response:
            response.raise_for_status()
            data = await response.json()

        if data.get("success") is not True:
            raise APIError(data.get("msg", "Unknown error"))

        return data["data"]

    async def score_quiz_problem_result(
        self,
        classroom_id: int,
        problem_id: int,
        result_id: int,
        score: float,
        comment: str = "",
    ) -> None:
        url = "https://pro.yuketang.cn/v/quiz/new_score_subj_problem_result/"
        headers = {
            "Accept": "application/json, text/plain, */*",
            "classroom-id": str(classroom_id),
        }
        payload = {
            "classroom_id": classroom_id,
            "quiz_problem_id": problem_id,
            "quiz_problem_result_id": result_id,
            "score": score,
            "comment": {"content": comment},
        }

        async with self.session.post(url, headers=headers, json=payload) as response:
            response.raise_for_status()
            data = await response.json()

        if data.get("success") is not True:
            raise APIError(data.get("msg", "Unknown error"))
