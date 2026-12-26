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

Note the recipe here specifies `py39-libusb1`. In case this is out of date, you need to choose
the usb package appropriate to the version of python that runs by default as `python3`.

```
sudo pkg install inkscape py39-libusb1
cd /tmp
wget -c "https://github.com/fablabnbg/inkscape-silhouette/archive/main.zip"
unzip main.zip
cd inkscape-silhouette-main
sudo make install   # OR: make install-local  # latter installs only for this user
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

"Send to Silhouette" now works with the Python that comes with Inkscape. You do not need to install any Python
packages, but you must untick "Preview", because Inkscape's Python does not include `matplotlib`.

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

```python
>>> import usb.core
>>> usb.core.find()
<usb.core.Device object at 0xb720fb8c>
>>>
```

If this reports `no usb.core.Device` to you, please help troubleshoot.

```python
python
>>> import usb.core
>>> usb.version_info[0]
```

This fails on win32/64 with 'module has no attribute 'version info' which then causes Graphtec.py to error even though usb.core is installed.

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
