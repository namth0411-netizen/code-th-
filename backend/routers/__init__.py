from typing import Annotated
from pydantic import Field

Id = Annotated[int, Field(gt=0, le=2**63 - 1)]
