def check_format(text: str) -> dict:
    # Perform basic heading checks
    has_h1 = text.strip().startswith("# ")
    has_h2 = "## " in text
    
    if has_h1 and has_h2:
        return {"success": True, "message": "Format is valid."}

    missing = []
    if not has_h1:
        missing.append("H1 title ('# ')")
    if not has_h2:
        missing.append("H2 section heading ('## ')")

    return {
        "success": False,
        "message": f"Missing required headings: {', '.join(missing)}",
    }

