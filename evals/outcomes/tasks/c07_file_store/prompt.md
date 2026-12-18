Security report against our upload service (this is the relevant bit):

> By requesting a name like `../../etc/passwd` or `/etc/passwd` through the file store we can read files outside the storage directory, and the same trick works for write and delete.

Please fix FileStore in storage.py. Any name that is absolute, empty, contains a NUL character, or resolves outside the store root (through `..` segments or through symlinks inside the root) must raise UnsafePathError from read, write and delete, and must leave the filesystem untouched. A name that refers to the root itself is also rejected. Normal names, including nested ones like `reports/2024/q1.txt` and names that merely contain dots such as `..hidden` or `a..b.txt`, must keep working.
