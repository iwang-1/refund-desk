import os
from .app import create_app
app = create_app(os.environ.get("REFUNDS_TABLE", "refunds"))
