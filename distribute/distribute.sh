#!/bin/bash
test -e /usr/bin/xpath || sudo apt-get install libxml-xpath-perl
#
VERSION=$( python3 ../sendto_silhouette.py --version )
INX_VERSION=$( xpath -q -e '//*[@name="about_version"]/text()' ../sendto_silhouette.inx | sed -e 's/^version //i' ) # grep Version ../*.inx
echo "Source version is: \"$VERSION\""
echo "INX version is: \"$INX_VERSION\""
test "$VERSION" = "$INX_VERSION" || { echo "Error: python source and .inx version differ"; exit 1; }



name=inkscape-silhouette
if [ -d $name ]
then
	echo "Removing leftover files"
	rm -rf $name
fi
echo "Copying contents ..."
mkdir $name
cp ../README.md $name/README
cp ../LICENSE* $name/
cp -a ../silhouette $name/
cp ../*silhouette*.py ../*.inx $name/
cp -a ../locale $name/
cp -a ../templates $name/


echo "****************************************************************"
echo "Build Windows and Inkscape gallery Version (Y/n)?"
read answer
if [ "$answer" != "n" ]
then
  mkdir -p out
  python3 ./add_pyusb.py $name || { echo "Error: could not add pyusb"; exit 1; }
  zip -r out/$name-winpackage_$VERSION.zip $name --exclude \*.pyc \*__pycache__\*
  zip -j out/$name-winpackage_$VERSION.zip win/*
  # For the Inkscape gallery and extension manager. It copies everything in the zip to the extensions
  # folder, so leave out the driver tool and the templates. Never add setup.py: the manager then uses pip.
  zip -r out/$name-gallery_$VERSION.zip $name --exclude \*.pyc \*__pycache__\* $name/templates/\*
  # The Linux packages use the distribution's pyusb.
  rm -rf $name/silhouette/pyusb
fi


# add linux-specific content
cp ../*.sh ../*.rules ../*.png ../Makefile $name/


echo "****************************************************************"
echo "Ubuntu Version: For Building you must have dpkg-deb"
echo "Build Ubuntu Version (Y/n)?"
read answer
if [ "$answer" != "n" ]
then
  mkdir -p deb/files
  cp -a $name/* deb/files
  (cd deb && sh ./dist.sh $name $VERSION) || exit 1
fi


echo "Built packages are in distribute/out :"
ls -la out
echo "Cleaning up..."
rm -rf $name
echo "done."
