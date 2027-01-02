# inkscape-silhouette contributing

This file outlines guidelines and instructions for contributors who wish to contribute to the project. It may include information on how to submit bug reports, suggest enhancements, or create pull requests.

## Developer Commands

Use `make help` to find all makefile commands you can use as a developer

 - **clean**: Cleanup generated/compiled files and restore project back to nominal state
 - **dist**: Genearate OS specific packagings and install files (Windows, Linux Distros, etc...)
 - **help**: Show help for each of the Makefile recipes.
 - **install-local**: Use this with `make install-local` to install just in your user account
 - **install**: Install is used by dist or use this with this command `sudo make install` to install for all users
 - **mdhelp**: Render help for each of the Makefile recipes in a markdown friendly manner
 - **mo**: Compile transations for different human languages into binary .mo file for internationalisation and localisation purposes. (e.g. ./po/de.po)
 - **test**: run local test (Must have umockdev installed)

## Supported Python versions

Only [maintained Python versions](https://endoflife.date/python) are supported. When this changes, update the list in the
[README](./README.md#python-versions) and the versions in `.github/workflows/run-tests.yml`.

## Python packages in the Windows package

The Python that comes with Inkscape for Windows has no `pyusb`, so `distribute/add_pyusb.py` downloads it with `pip` and adds
it as `silhouette/pyusb`. Both `make dist` (for the Windows zip) and the Windows tests use this script. It needs `pip` and an
internet connection. The version and hash are set in `distribute/win-requirements.txt`. All other installs use the `pyusb` of the system, so it is not in this repository.

If you run the extension from a clone, install the requirements first: `python3 -m pip install -r requirements.txt`.
To use a clone with Inkscape's own Python on Windows, run `python distribute/add_pyusb.py .` with another Python instead,
because `pip` is blocked in Inkscape's Python.

## Inkscape gallery

`make dist` also builds `inkscape-silhouette-gallery_*.zip` for Inkscape's extension manager. To let users find the extension
there, [upload this file](https://inkscape.org/develop/extensions/) to the gallery on inkscape.org in the category "Extensions",
and ask for a review. The extension manager only finds reviewed extensions. Mention in the description that:

* Windows needs a USB driver, which the extension manager cannot install. Link to the [Windows instructions](./README.md#windows).
* Linux may need a udev rule for USB.
* macOS needs `install_osx.sh` instead.

Do not upload the "Source code" zip from GitHub. It contains `setup.py`, so the extension manager tries to install it with `pip`,
which fails on Windows.
