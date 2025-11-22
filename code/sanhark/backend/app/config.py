from pydantic_settings import BaseSettings
from typing import List

class Settings(BaseSettings):
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    FRONTEND_URL: str = "http://localhost:5173"
    MAX_FILE_SIZE: int = 10485760
    UPLOAD_DIR: str = "uploads"
    ALLOWED_EXTENSIONS: str = "sch,brd,kicad_sch,kicad_pcb,pdf,png,jpg,jpeg,svg"
    
    # Supabase 설정
    SUPABASE_URL: str = ""
    SUPABASE_KEY: str = ""
    
    # AI API 설정
    # OPENAI_API_KEY: str = ""
    GEMINI_API_KEY: str = ""
    
    @property
    def allowed_extensions_list(self) -> List[str]:
        return self.ALLOWED_EXTENSIONS.split(",")
    
    class Config:
        env_file = ".env"

settings = Settings()