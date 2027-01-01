# Changelog

## [1.30.1](https://github.com/fablabnbg/inkscape-silhouette/compare/v1.30.0...v1.30.1) (2027-01-01)


### Bug Fixes

* apply a loaded preset to the selected row in Multi Action ([2fedd6a](https://github.com/fablabnbg/inkscape-silhouette/commit/2fedd6a1921e8c5bebb170fafe82941fb66e62a8))
* follow the SVG rules for dash patterns in perforated cuts ([#442](https://github.com/fablabnbg/inkscape-silhouette/issues/442)) ([dbf325a](https://github.com/fablabnbg/inkscape-silhouette/commit/dbf325afb8dc7db5e77c96d3dba4756f859ce1da))
* install the translations on macOS ([f8e879d](https://github.com/fablabnbg/inkscape-silhouette/commit/f8e879d1840e6c8e76f50c9e42c8729a1cd84d42)), refs [#357](https://github.com/fablabnbg/inkscape-silhouette/issues/357)
* keep unsaved edits and the selected row when using presets ([929cb38](https://github.com/fablabnbg/inkscape-silhouette/commit/929cb38ff20ee68b57154cae57dad9375eb9f6bc))
* make Multi Action cut on Windows ([554c675](https://github.com/fablabnbg/inkscape-silhouette/commit/554c67555a4375a2b2ca1899103d726b92d16798))
* make the up and down buttons work in Multi Action ([b0e1935](https://github.com/fablabnbg/inkscape-silhouette/commit/b0e193508d89e5dbb91313f9fd96c44f49ee1bcd))
* remove call to missing function with unblock_inkscape ([843f131](https://github.com/fablabnbg/inkscape-silhouette/commit/843f1310470ed69440c1709ddf4ea90019cb84bf))
* show Multi Action errors raised before the window opens ([f8a5093](https://github.com/fablabnbg/inkscape-silhouette/commit/f8a509367c653e8d842bf1cdcff46161000221f3))
* show Multi Action log after the window closes ([91e032f](https://github.com/fablabnbg/inkscape-silhouette/commit/91e032fbc4fec75e6b408a8bccc75064bce554c2))
* update Linux and Windows instructions for current systems. ([a991f3b](https://github.com/fablabnbg/inkscape-silhouette/commit/a991f3b4f07c669d2a252af00ccf2a40ef94c3b4))

## [1.30.0](https://github.com/fablabnbg/inkscape-silhouette/compare/v1.29.0...v1.30.0) (2026-12-23)


### Features

* add a test cut option ([5fac71d](https://github.com/fablabnbg/inkscape-silhouette/commit/5fac71d7b56c315785116f8a053a2c0f94a26b11))
* add bluetooth support ([9b58fb6](https://github.com/fablabnbg/inkscape-silhouette/commit/9b58fb692563105c0f673eba4a971209a40b385c))
* add Cameo 5 Alpha A4 regmark template ([7fbb97e](https://github.com/fablabnbg/inkscape-silhouette/commit/7fbb97ef351050200dae5c7ad8e1b48d6643f9f2))
* Add full registration marks (print-and-cut) support for Silhouette Cameo Pro MK-II ([39a349d](https://github.com/fablabnbg/inkscape-silhouette/commit/39a349d7b1fc6cf99323087453f46c7b47b7d194))
* add macOS Bluetooth LE transport ([d883d2a](https://github.com/fablabnbg/inkscape-silhouette/commit/d883d2af06a14060fb91830e6922b929500ce9d3))
* Add support for Silhouette Cameo 5 Alpha Plus ([#370](https://github.com/fablabnbg/inkscape-silhouette/issues/370)) ([c54a94e](https://github.com/fablabnbg/inkscape-silhouette/commit/c54a94ece452a987c2fa8cafbab22c947a3ae38a))
* Enable generating Cameo 5A (four-corner) regmarks ([4811b42](https://github.com/fablabnbg/inkscape-silhouette/commit/4811b42cdd9f9429f3bb0b4b9d70997b6c67703f))
* **translations:** add Basque (eu) translation ([e83a1e5](https://github.com/fablabnbg/inkscape-silhouette/commit/e83a1e568c429d4bc223e328882c1cfbbc4b2aa5))


### Bug Fixes

* abort jobs when media is not loaded ([c86094d](https://github.com/fablabnbg/inkscape-silhouette/commit/c86094ddc15bee62869917a9a6ba1a34681058cc))
* align BLE transport with protocol findings ([380fdf7](https://github.com/fablabnbg/inkscape-silhouette/commit/380fdf7b86ac2d50f181fa4e2c718a3b5cefa958))
* answer registration mark searches in dry runs ([1eb3894](https://github.com/fablabnbg/inkscape-silhouette/commit/1eb389407948d518b43911f878571f5e6ebc43ac)), refs [#397](https://github.com/fablabnbg/inkscape-silhouette/issues/397)
* **distribute:** update Windows INSTALL.txt and stop on a version mismatch ([075ee76](https://github.com/fablabnbg/inkscape-silhouette/commit/075ee760b5857189128c1e5ab25670167a6509ed)), refs [#422](https://github.com/fablabnbg/inkscape-silhouette/issues/422)
* isolate wxPython from Inkscape libraries ([cca1427](https://github.com/fablabnbg/inkscape-silhouette/commit/cca14276152024fc670843770071f91e7532a814))
* libusb0 deprecation warning and mask matplotlib bug ([#430](https://github.com/fablabnbg/inkscape-silhouette/issues/430)) ([81693d2](https://github.com/fablabnbg/inkscape-silhouette/commit/81693d28fd766f1560272349e76ccdf1dbd594e3))
* omit deprecated return value ([3ea6aac](https://github.com/fablabnbg/inkscape-silhouette/commit/3ea6aac40795e673fbcd1578a1863cd677e51828)), refs [#342](https://github.com/fablabnbg/inkscape-silhouette/issues/342)
* recognise the Portrait 2 and Cameo 3 by their Bluetooth firmware reply ([#404](https://github.com/fablabnbg/inkscape-silhouette/issues/404)) ([25717e8](https://github.com/fablabnbg/inkscape-silhouette/commit/25717e8a3fece67c4dd24f71dc950d4b30f92810))
* remove unncecessary X-offset that breaks cutting added due to experimentation ([1179210](https://github.com/fablabnbg/inkscape-silhouette/commit/11792104ae146e8ace9aa9e950f5b36b9c891740))
* say that nothing was sent when the preview needs matplotlib ([ff088ca](https://github.com/fablabnbg/inkscape-silhouette/commit/ff088ca75834ffd5d523ff078dca68257a821b28)), refs [#424](https://github.com/fablabnbg/inkscape-silhouette/issues/424)
* send the AutoBlade depth to the Portrait 2 ([#405](https://github.com/fablabnbg/inkscape-silhouette/issues/405)) ([8074880](https://github.com/fablabnbg/inkscape-silhouette/commit/8074880cb932d86e6fd3328e70b31d585366ee60))
* Translation issue ([#365](https://github.com/fablabnbg/inkscape-silhouette/issues/365)) [skip ci] ([ff3a7f0](https://github.com/fablabnbg/inkscape-silhouette/commit/ff3a7f08ddd19d6882e1992f7c33a4bc4b20c5b1))
* **translations:** complete and correct Spanish (es) translation ([bd63aa8](https://github.com/fablabnbg/inkscape-silhouette/commit/bd63aa85efcfdb37e4a62aeb8c2a3b007bcd3025))


### Reverts

* leave wxPython startup unchanged ([d1fdbca](https://github.com/fablabnbg/inkscape-silhouette/commit/d1fdbca76f3232def5d645b24b71408b8a96e83e))
