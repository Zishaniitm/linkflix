import uvicorn

from . import config

if __name__ == "__main__":
    uvicorn.run("server.main:app", host=config.HOST, port=config.PORT, log_level="info", access_log=False,
                proxy_headers=config.BEHIND_PROXY, forwarded_allow_ips="*" if config.BEHIND_PROXY else None)
