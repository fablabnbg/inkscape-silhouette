#!/usr/bin/env python3
'''
Makes installing inkscape_silhouette easier on OSX

This installer adds the extension to the user's local Inkscape extensions rather
than inside the Inkscape.app bundle. This should, in theory, allow it to survive
between inscape upgrades.

@author: Brian Bustin
@contact: brian at bustin.us
'''
import os, sys, shutil, logging, subprocess, tempfile
import platform
import re
from pathlib import Path

logger = logging.getLogger(__name__)

prerequisites = ["cssselect", "xmltodict", "lxml", "pyusb", "libusb1",
                 "numpy", "tinycss2", "matplotlib", "wxPython", "bleak", "async-timeout"]
extensions_dir = os.path.join(os.path.expanduser("~"), "Library","Application Support","org.inkscape.Inkscape","config","inkscape","extensions")
extension_files = ["sendto_silhouette.inx", "sendto_silhouette.py",
                   "silhouette_multi.inx",  "silhouette_multi.py",
                   "render_silhouette_regmarks.inx", "render_silhouette_regmarks.py",
                   "silhouette"]

inkscape_python_version = "3.10"


def install_inkscape_silhouette():
    try:
        logger.info("inkscape_silhouette install starting")

        # make sure this is os x
        logger.debug("making sure running on Mac OS")
        sys_platform = sys.platform.lower()
        logger.debug("platform: %s", sys_platform)
        if not sys_platform.startswith('darwin'):
            logger.error("Installer only works with Mac OS")
            return

        if not os.path.isdir(extensions_dir):
            logger.info("creating extensions dir %s", extensions_dir)
            os.makedirs(extensions_dir)
        py_path = Path(sys.argv[1])
        ink_py = py_path.name.replace("python", "")
        if re.match(r"3\.[0-9]+", ink_py):
            logger.info("detected inkscape python version: %s", ink_py)
            global inkscape_python_version
            inkscape_python_version = ink_py
        else:
            logger.info("could not detect inkscape python version from path %s", py_path)
        install_prerequisites()
        install_extension()
        install_translations()
        logger.info("inkscape_silhouette extension install ended")
    except Exception as ex:
        logger.warning("inkscape_silhouette install was unsuccessful. Please check previous messages for the cause. Details: %s", ex)


def install_prerequisites():
    logger.info("installing inkscape_silhouette prerequisites")
    for prerequisite in prerequisites:
        logger.debug("installing %s", prerequisite)
        impl = "cp"
        abi = impl + inkscape_python_version.replace('.', '')
        machine = platform.machine()
        # we are not allowed to execute inkscape's python3 from shell anymore
        # https://gitlab.com/inkscape/inkscape/-/work_items/6047
        # therefore we use system pip3 to install into extensions directory
        # with specific platform compatibility tags
        pip_cmd = f"pip3 install --target '{extensions_dir}' " \
                  f"--python-version {inkscape_python_version} --implementation {impl} --abi {abi} " \
                  f"--platform macosx_11_0_{machine} --only-binary=:all: " \
                  f"--upgrade {prerequisite}"
        try:
            return_code = subprocess.call(pip_cmd, shell=True)
            if return_code > 0:
                raise OSError(
                    f"command returned code {return_code}"
                )
        except OSError:
            logger.error("unable to install module. Try running '%s' manually", pip_cmd)
            raise


def check_libusb():
    logger.info("making sure libusb is installed")
    try:
        import usb.core
    except ImportError:
        logger.error("pyusb is not installed. Install script usually fails here on first attempt. Running it again should allow installation to complete.")
        raise

    try:
        usb.core.find()
    except usb.core.NoBackendError:
        logger.error("libusb is probably not installed. Refer to the instructions in README.md to install it.")
        raise
    except Exception as ex:
        logger.error("something is not right with either pyusb or libusb. Details: %s", ex)
        raise


def install_extension():
    logger.info("installing extension")
    for file in extension_files:
        path = os.path.join(os.getcwd(), file)
        if os.path.isfile(path):
            logger.debug("copying %s => %s", path, extensions_dir)
            shutil.copy(path, extensions_dir)
        else:
            destination_dir = os.path.join(extensions_dir, file)
            if os.path.isdir(destination_dir):
                logger.info("directory already exists '%s'. Removing it and recreating it.", destination_dir)
                shutil.rmtree(destination_dir)
            logger.debug("copying %s => %s", path, destination_dir)
            shutil.copytree(path, destination_dir)


def install_translations():
    """
    Compile po/*.po to where Inkscape looks for the translations of a user
    extension. Macs do not come with msgfmt, so this uses the Babel package,
    which is only needed here and therefore goes to a temporary directory.
    """
    logger.info("installing translations")
    with tempfile.TemporaryDirectory() as babel_dir:
        try:
            subprocess.check_call(["pip3", "install", "--quiet", "--target", babel_dir, "babel"])
            sys.path.insert(0, babel_dir)
            from babel.messages.mofile import write_mo
            from babel.messages.pofile import read_po

            for po_file in sorted(Path("po").glob("*.po")):
                mo_file = Path(extensions_dir, "locale", po_file.stem, "LC_MESSAGES", "inkscape-silhouette.mo")
                logger.debug("compiling %s => %s", po_file, mo_file)
                with open(po_file, "rb") as po:
                    catalog = read_po(po)
                mo_file.parent.mkdir(parents=True, exist_ok=True)
                with open(mo_file, "wb") as mo:
                    write_mo(mo, catalog)
        except Exception as ex:
            # the extension works without them, in English
            logger.warning("could not install the translations. Details: %s", ex)
        finally:
            if babel_dir in sys.path:
                sys.path.remove(babel_dir)


def uninstall_extension():
    logger.info("uninstalling extension")
    for file in extension_files:
        file_path = os.path.join(extensions_dir, file)
        logger.debug("deleting %s", file_path)
        try:
            os.remove(file_path)
        except OSError:
            logger.info("unable to delete %s. It may have been previously removed or was never installed", file_path)


if __name__ == "__main__":
    import logging.handlers

    log_level = logging.INFO

    # set up logging
    logger.setLevel(log_level)
    log_console = logging.StreamHandler()
    log_console.setLevel(log_level)
    log_formatter = logging.Formatter('%(levelname)s: %(message)s')
    log_console.setFormatter(log_formatter)
    logger.addHandler(log_console)

    # run installer
    install_inkscape_silhouette()
