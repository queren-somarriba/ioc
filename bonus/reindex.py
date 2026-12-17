import threading

index_lock = threading.Lock()


def full_reindex(disk_paths, indexed_paths, index_file, remove_file):
    """Rebuild the index so that it matches the files on disk.

    Args:
        disk_paths: Iterable of indexable file paths found on disk.
        indexed_paths: Iterable of file paths currently in the index.
        index_file: Callable that (re)indexes one file.
        remove_file: Callable that drops all chunks of one file.

    Returns:
        A dict with the number of indexed and removed files.
    """
    with index_lock:
        on_disk = set(disk_paths)
        stale = set(indexed_paths) - on_disk
        for path in stale:
            remove_file(path)
        for path in on_disk:
            index_file(path)
        return {"indexed": len(on_disk), "removed": len(stale)}
