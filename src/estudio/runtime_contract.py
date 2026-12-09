"""Process-level contracts shared by the entry point and desktop launcher."""

# A desktop process requests a fresh setup process after an orderly exit.
SETUP_RESTART_EXIT_CODE = 76
# The supervisor identifies the managed profile inherited by its child.
TEMP_SESSION_ENV = "ESTUDIO_TEMP_SESSION"
