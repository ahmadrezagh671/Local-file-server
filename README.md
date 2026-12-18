# Simple Fileserver

A nicer `python -m http.server` for sharing files on your local network.

![Screenshot](docs/screenshot.png)

- Clean file list with search and sorting (name, type, size, date)
- Download and Copy link buttons
- Works with download managers (resume and multi-connection downloads)
- No dependencies, Python 3.7+

## Usage

Run it in the folder you want to share:

```
python fileserver.py
```

Then open the printed `Local network` address from any device on your network.

```
python fileserver.py 9000          # different port
python fileserver.py -d ~/Downloads # share another folder
```

On Windows you can also double-click `start.bat`.

There is no password. Only use it on a network you trust.

## License

[MIT](LICENSE)
