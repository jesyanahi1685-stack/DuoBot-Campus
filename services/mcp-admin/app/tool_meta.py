"""Construcción de metadatos públicos para las herramientas MCP."""


def tool_meta(access: dict, errors: dict[str, str]) -> dict:
    return {
        "duobot": {
            "version": 1,
            "access": access,
            "errors": [
                {"code": code, "description": description}
                for code, description in errors.items()
            ],
        }
    }
