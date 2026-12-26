def get_entry_settings(entry):
    """Return the effective AreaGuard settings."""

    return {
        **entry.data,
        **entry.options,
    }