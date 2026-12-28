# ruleid: atomic-sandbox-recovery
recovery.write_text(data)
# ok: atomic-sandbox-recovery
record_install(recovery, serial, installed)


def record_install(path, serial, installed):
    # ruleid: atomic-sandbox-recovery
    with path.open('w') as handle:
        handle.write(data)
    # ok: atomic-sandbox-recovery
    os.replace(snapshot, path)
