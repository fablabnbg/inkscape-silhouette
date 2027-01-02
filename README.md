# inkscape-silhouette

[![Run Python tests](https://github.com/fablabnbg/inkscape-silhouette/actions/workflows/run-tests.yml/badge.svg)](https://github.com/fablabnbg/inkscape-silhouette/actions/workflows/run-tests.yml)

An extension to drive a Silhouette Cameo and similar plotter devices from within inkscape.
100% pure python, on top of the libusb backend.

Here is the wiki with photos and a video: https://github.com/fablabnbg/inkscape-silhouette/wiki

## Supported Devices

This extension should work with the following devices:

* Silhouette Portrait
* Silhouette Portrait 2 (working confirmed)
* Silhouette Portrait 3
* Silhouette Portrait 4 (working confirmed)
* Silhouette Cameo
* Silhouette Cameo 2
* Silhouette Cameo 3
* Silhouette Cameo 4
* Silhouette Cameo 4 Plus
* Silhouette Cameo 4 Pro (working confirmed)
* Silhouette Cameo 5
* Silhouette Cameo 5 Plus
* Silhouette Cameo 5 Alpha
* Silhouette Cameo 5 Alpha Plus (working confirmed)
* Silhouette Cameo Pro MK-II (working confirmed)
* Silhouette Curio (partial success confirmed in #36)
* Craft Robo CC200-20
* Craft Robo CC300-20
* Silhouette SD 1
* Silhouette SD 2

---

## Installation

### Python versions

Only [Python versions that are still maintained](https://endoflife.date/python) are supported. In December 2026, these are
Python 3.11 to 3.15. Other versions may work, but problems with them will not be fixed.

Inkscape for Windows and macOS comes with its own Python, so there the Inkscape version decides:

* Windows: use Inkscape 1.3.2 or newer. With Inkscape 1.1 or older, the extension does not start.
* macOS: Inkscape 1.4.4 still comes with Python 3.10, which is no longer maintained. The extension works with it for now.

### Ubuntu 24.04, Debian 12, Linux Mint 22 and newer

<details>
<summary>Click to get steps</summary>

WARNING: do not use the Snap or Flatpak package of Inkscape, which is often what the software center installs.
It may not be able to reach the cutter ("No backend available"). Uninstall it and use the apt package as shown here.

#### Install Inkscape

This extension needs Inkscape 1.0 or newer. On Ubuntu and Linux Mint, the Inkscape team's PPA has the latest version:

```bash
sudo add-apt-repository ppa:inkscape.dev/stable   # not on Debian
sudo apt update
sudo apt install inkscape
```

#### Install inkscape-silhouette

Download the `*.deb` file from the Assets section of the latest release:
https://github.com/fablabnbg/inkscape-silhouette/releases

Then install it with `apt`, which also installs the required python packages:

```bash
sudo apt install ./inkscape-silhouette_*.deb
```

You do not need `pip` or a virtual environment. (`dpkg -i` does not install the required packages. If you used it, run `sudo apt install -f` afterwards.)

</details>

### Ubuntu / Debian / Linux Mint from source

<details>
<summary>Click to get steps</summary>

```bash
# Tools for the install, and the python packages the extension needs
sudo apt install git make gettext python3-usb python3-wxgtk4.0 python3-numpy python3-lxml \
  python3-xmltodict python3-cssselect python3-tinycss2 python3-matplotlib

git clone https://github.com/fablabnbg/inkscape-silhouette.git
cd inkscape-silhouette
sudo make install     # for all users
# or: make install-local   # just for your user account
```

Restart inkscape, check that you see new menu entries "Extensions -> Export -> Send to Silhouette"
and " ... -> Silhouette Multi Action".

</details>

### openSUSE

<details>
<summary>Click to get steps</summary>

Install the necessary packages (names as in Leap 16 and Tumbleweed). Do not use the Flatpak package of Inkscape:

```shell
sudo zypper install inkscape git make gettext-tools python3-pyusb python3-wxPython python3-numpy python3-lxml \
  python3-xmltodict python3-cssselect python3-tinycss2 python3-matplotlib
git clone https://github.com/fablabnbg/inkscape-silhouette.git
cd inkscape-silhouette
```

and then either `make install-local` to install just for your user account, or `sudo make install`

</details>

### Arch Linux

<details>
<summary>Click to get steps</summary>

```shell
sudo pacman -S --needed inkscape git make gettext python-pyusb python-wxpython python-xmltodict python-matplotlib
git clone https://github.com/fablabnbg/inkscape-silhouette.git
cd inkscape-silhouette
```

and then either `make install-local` to install just for your user account, or `sudo make install`

</details>

### Fedora Linux

<details>
<summary>Click to get steps</summary>

Install the necessary packages. Do not use the Flatpak package of Inkscape:
`sudo dnf install inkscape git make gettext python3-pyusb python3-wxpython4 python3-xmltodict python3-matplotlib`

Clone the inkscape-silhoutte repo and make/install the extension:
```shell
git clone https://github.com/fablabnbg/inkscape-silhouette.git
cd inkscape-silhouette
sudo make install
```
Add a new rule file to the udev device manager:
`sudo nano /etc/udev/rules.d/99-graphtec-silhouette.rules`

And add the following:
`SUBSYSTEM=="usb", ATTR{idVendor}=="0b4d", ATTR{idProduct}=="1137", MODE="666"`

Finally, load the file with:
`sudo udevadm trigger`
 
</details>

### Mac OS X

<details>
<summary>Click to get steps</summary>

* Install `libusb` prerequisite:
  * Either using Homebrew http://brew.sh/ `brew install libusb`,
  * or MacPorts https://www.macports.org/ `port install libusb`.
* Install Inkscape
    * Either with homebrew: `brew install inkscape`
    * Or manually from their [website](https://inkscape.org/)
* Install the extension:
  * `./install_osx.sh`

The installer includes `bleak` Python library, which provides Bluetooth Low Energy support. 
On the first BLE scan, macOS may ask for Bluetooth permission for Inkscape; allow it to discover and connect to the cutter. 
If it doesn't, add Inkscape manually under **System Settings → Privacy & Security → Bluetooth**.

</details>

### FreeBSD

<details>
<summary>Click to get steps</summary>

```shell
# Inkscape, the tools for the install, and the python packages the extension needs.
# The names with a "/" select the package for FreeBSD's default python version.
sudo pkg install inkscape python3 gettext-tools devel/py-pyusb math/py-matplotlib
# Only for "Silhouette Multi Action":
sudo pkg install devel/py-xmltodict x11-toolkits/py-wxpython

cd /tmp
fetch -o main.zip https://github.com/fablabnbg/inkscape-silhouette/archive/main.zip
unzip main.zip
cd inkscape-silhouette-main
make install-local   # just for your user account
# or: sudo make install PREFIX=/usr/local   # for all users
```

</details>


### Windows

<details>
<summary>Click to get steps</summary>

#### Driver 

These steps must be done with Silhouette device plugged in to USB port.

* Run Zadig **2.4**: `zadig-2.4.exe` is in the `inkscape-silhouette-winpackage_*.zip` file (see below), or download it
  from https://zadig.akeo.ie/downloads/. The newest version installs `libusb-win32` 1.4.0, which may not work
  ("No backend available").
* Go to menu options `List all devices`
* Look for USB Printing Support in the dropdown list
* Ensure USB ID is: `0B4D` (Graftek America)
* Select driver `libusb-win32 (v1.2.6.0)` which will install a `libusb0`-Port for Windows
* Click replace driver

To later undo:

* Run Zadig again
* Go to menu options `List all devices`
* Look for USB Printing Support in the dropdown list
* Ensure USB ID is: `0B4D` (Graftek America)
* Select driver `WinUsb` which will undo the prior change.
* Click replace driver

#### Silhouette inkscape extension itself

* Download the `inkscape-silhouette-winpackage_*.zip` file from the Assets section of the latest release:
  https://github.com/fablabnbg/inkscape-silhouette/releases
* Copy the contents of the folder `inkscape-silhouette` in this zip to `%APPDATA%\inkscape\extensions`
  (for your user only), or to `C:\Program Files\Inkscape\share\inkscape\extensions` (for all users)
* Restart inkscape

Use this zip file, not GitHub's "Source code" downloads. Only this zip includes `pyusb`, which the extension needs
and Inkscape's Python does not have. For a git clone, see [CONTRIBUTING](./CONTRIBUTING.md#python-packages-in-the-windows-package).

"Send to Silhouette" now works with the Python that comes with Inkscape. You do not need to install any Python
packages, but you must untick "Preview", because Inkscape's Python does not include `matplotlib`.

#### Alternative: install with Inkscape's extension manager

Instead of copying the files, you can let Inkscape's extension manager install them:

* If you copied the extension to an extensions folder before, delete it there first. Otherwise you have it twice.
* Download the `inkscape-silhouette-gallery_*.zip` file from the Assets section of the latest release:
  https://github.com/fablabnbg/inkscape-silhouette/releases
* In Inkscape, open "Extensions" > "Manage Extensions...", go to the tab "Install Packages", and select this zip file
  with the folder button
* Restart Inkscape

The extension manager **cannot install the USB driver**. To connect by USB, you still need to do the [Driver](#driver) step once.
To connect by Bluetooth, you do not need this driver, see [Connecting over Bluetooth](./USERGUIDE.md#connecting-over-bluetooth).

#### Optional: Preview and Multi Action

Preview needs `matplotlib`, and "Silhouette Multi Action" needs `wxPython`. Neither can be installed into
Inkscape's own Python: `pip` is blocked there (PEP 668), and their packages for Windows do not fit it.
To use these features, let Inkscape use a normal Python instead.
Inkscape then uses it for all Python extensions, so other extensions may need more packages there.

* Install Python 3.14 (64-bit) from https://www.python.org/downloads/windows/
* In a command prompt, install the packages and show where this Python is:

  ```bat
  py -3.14 -m pip install numpy pyusb lxml cssselect tinycss2 matplotlib wxPython xmltodict pillow pyserial scour requests packaging
  py -3.14 -c "import sys; print(sys.executable)"
  ```

* Close all Inkscape windows
* Open `%APPDATA%\inkscape\preferences.xml` in a text editor, find `id="extensions"` and add this line below it.
  Use the path shown by the second command, with `pythonw.exe` instead of `python.exe`:

  ```xml
  python-interpreter="C:\path\to\pythonw.exe"
  ```

* Start inkscape

To undo this, close Inkscape and remove the line again.

</details>

---

## Usage

### GUI

Refer to the [userguide instructions](./USERGUIDE.md) for further details.

### CLI

Run `sendto_silhouette.py --help` for information on CLI usage.

### Bluetooth

Bluetooth-capable cutters (Cameo 3 and newer, Portrait 2 and newer, Curio 2, and similar) can be driven wirelessly instead of over USB. The **Bluetooth** tab offers two transports:

- **Bluetooth Classic (RFCOMM)** on Linux and Windows. Pair the cutter with the operating system and select it by MAC address.
- **Bluetooth Low Energy (BLE)** through `bleak`. BLE does not require Bluetooth Classic pairing and selects the cutter by its advertised name or an optional platform-local identifier. The macOS installer includes this dependency.

The complete BLE flow has been verified with Inkscape 1.4.4 on macOS and a Silhouette Cameo 5 Alpha using the pen attachment. Other platforms supported by `bleak` may also work, but the current physical hardware verification is on macOS. See [Connecting over Bluetooth](./USERGUIDE.md#connecting-over-bluetooth) for step-by-step instructions.

---

## Templates
* Templates showing the cutting mat on a background layer can be found in `examples/mat_templates`
* Copy those files into the `templates` subdirectory below inkscapes configuration directory
* To identify the correct path open inkscape's preferences and selecting `System`. There you find the path as `User templates`
* Those templates can then be selected within the dialog available through `File` &rarr; `New from Template...`
* Once you have created a new document from those templates you can import other `*.svg`-files and place the contained objects for cutting

## Troubleshooting

If you see `No module named 'usb'`, the Python that Inkscape uses has no `pyusb`:

* Windows: install the extension from the `inkscape-silhouette-winpackage_*.zip` file, which includes it. See [Windows](#windows).
* Other systems: install the usb package from the [installation steps](#installation) for your system.

To check the USB connection, run these commands with the Python that Inkscape uses:

```python
>>> import usb.core
>>> usb.core.find()
<usb.core.Device object at 0xb720fb8c>
>>>
```

On Windows with Inkscape's own Python (`C:\Program Files\Inkscape\bin\python.exe`), first add the `pyusb` that comes with
the extension. If you installed the extension for all users, use that folder instead. Up to version 1.30.0, the last
folder is called `pyusb-1.0.2`:

```python
>>> import os, sys
>>> sys.path.append(os.environ['APPDATA'] + '/inkscape/extensions/silhouette/pyusb')
```

If this reports `no usb.core.Device` to you, please help troubleshoot.

## Features

* Path sorting for monotonic cut. We limit backwards movement to only a few
  millimeters, and make the knife pull only towards sharp corners
  so that most designs can be done without a cutting mat!
* Coordinate system conforms to inkscape SVG.
* Exact Margins. Can start at (0,0).
* Pen mode used to avoid the precut movement of the knife.
  Those movements are visible a) at the left hand side, when
  starting, b) at each sharp turn.
* Bounding Box. Can optionally plot (or calculate only)
  the bounding box instead of plotting all strokes.
  This can be used (with low pressure=1 or removed knife) to just
  check, where the plot would be.
* Test cut. The "Test cut" option on the Options tab (`--testcut=True`) cuts
  a 10 mm square with a triangle inside instead of the document, to check
  pressure, speed and blade depth. It is cut 1.5 mm in from the position set
  by the X and Y offsets, along the same path as Silhouette Studio's test cut.
* The standalone script `arrow_test.py` can be used to test drive
  the `SilhoutteCameo` class.
* Robust communication with the device. Small writes and timeouts are
  handled gracefully. Timeouts will occur, when we travel far with low speed.
* Multipass: Can repeat each stroke multiple times to enhance plot or
  cut quality. This can also be used to attempt a cut without cutting mat, by
  applying very little pressure.
* reverse toggle options, to cut the opposite direction. This might also be
  helpful with mat-free cutting via multipass.
* honors hidden layers.
* Bluetooth support. Cutters can use Bluetooth Classic after operating-system
  pairing, or Bluetooth Low Energy without Classic pairing. See
  [Connecting over Bluetooth](./USERGUIDE.md#connecting-over-bluetooth).

## Misfeatures of InkCut that we do not 'feature'

* object transforms are missing most of the time.
* Stars, polygons, and boxes are plotted not closed, the final stroke
  is missing. (Must be me, no?)
* always plots all layers, even if hidden.

## TODO

* Test MatFree cutting strategy with the WC-Wunderbach-Wimpern font, which is especially
  well suited as a test-case.

* Improve MatFree cutting by finding a better scan sort algorithm.
  Wide shadow casting towards negative y?

* Implement paper-zip as a separate inkscape extension.

## References

* https://inkscape.gitlab.io/extensions/documentation/authors/
* https://inkscape.gitlab.io/extensions/documentation/authors/inx-widgets.html
* https://wiki.inkscape.org/wiki/ExtensionsSystem
