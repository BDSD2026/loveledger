from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    hedera_network: str = "testnet"
    hedera_account_id: str
    hedera_private_key: str
    hcs_topic_id: str
    nft_collection_id: str

    llm_base_url: str = "https://integrate.api.nvidia.com/v1"
    llm_api_key: str = "missing"
    llm_model: str = "meta/llama-3.1-70b-instruct"

    app_port: int = 8000
    show_rounds: int = 5
    entry_fee_hbar: int = 10
    refund_hbar: int = 5
    bet_platform_cut_pct: int = 10


settings = Settings()
