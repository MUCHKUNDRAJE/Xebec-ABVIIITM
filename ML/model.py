from pydantic import BaseModel

class GrammerModel(BaseModel):
    text: str

class ToneModel(BaseModel):
    text: str