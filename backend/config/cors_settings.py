"""Shared E-QUIZ CORS configuration."""


def configure_cors(namespace):
    middleware = "corsheaders.middleware.CorsMiddleware"

    namespace["INSTALLED_APPS"] = list(
        namespace["INSTALLED_APPS"]
    )

    if "corsheaders" not in namespace["INSTALLED_APPS"]:
        namespace["INSTALLED_APPS"].append("corsheaders")

    namespace["MIDDLEWARE"] = [
        middleware,
        *[
            item
            for item in namespace["MIDDLEWARE"]
            if item != middleware
        ],
    ]

    namespace.update({
        "CORS_ALLOW_ALL_ORIGINS": False,
        "CORS_ALLOWED_ORIGIN_REGEXES": [],
        "CORS_ALLOWED_ORIGINS": [
            "http://localhost:3000",
            "http://127.0.0.1:3000",
        ],
        "CORS_URLS_REGEX": r"^/api/.*$",
        "CORS_ALLOW_CREDENTIALS": False,
        "CORS_ALLOW_HEADERS": [
            "accept",
            "authorization",
            "content-type",
            "user-agent",
            "x-csrftoken",
            "x-requested-with",
        ],
        "CORS_ALLOW_METHODS": [
            "DELETE",
            "GET",
            "OPTIONS",
            "PATCH",
            "POST",
            "PUT",
        ],
        "CORS_PREFLIGHT_MAX_AGE": 600,
    })
