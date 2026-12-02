"""Legacy module alias for the canonical settings adapter."""
import sys
from estudio.config import settings

sys.modules[__name__] = settings
