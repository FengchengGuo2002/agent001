# 使用pydantic_settings配置环境变量
from pydantic_settings import BaseSettings, SettingsConfigDict
from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

# env_file=".env" 在当前目录下解析会报错，跳到.env目录就可以了
from app.paths import PROJECT_ROOT
ENV_FILE = PROJECT_ROOT
load_dotenv(PROJECT_ROOT / ".env", override=True)

class Settings(BaseSettings):

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        extra="ignore"
    )
    openai_api_key:str
    openai_base_url:str
    model_name:str

settings = Settings()

