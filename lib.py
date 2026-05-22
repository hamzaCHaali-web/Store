import re
def normalize_text(text):
    if not text:
        return ""

    text = text.lower()

    # remove spaces
    text = text.replace(" ", "")

    # remove dashes
    text = text.replace("-", "")

    # remove special chars
    text = re.sub(r'[^a-z0-9]', '', text)

    return text