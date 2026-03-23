from typing import List

from pydantic import BaseModel


class ParseRequest(BaseModel):
    path: List[str]


class ProgressResponse(BaseModel):
    status_code: int
    data: str = None


class ResultResponse(BaseModel):
    status_code: int
    message: str

