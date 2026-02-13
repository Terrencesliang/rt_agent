<<<<<<< HEAD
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
=======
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
>>>>>>> ba8f7ed2d439d0aeac02645bc4ff4958a15ae411
