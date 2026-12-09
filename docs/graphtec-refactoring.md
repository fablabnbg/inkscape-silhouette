# Graphtec refactoring: developer notes

## Layers and connection flow

- `silhouette/DeviceFactory.py` defines device identifiers, the device table and lookup helpers. `DeviceConnectionFactory` selects USB, RFCOMM or BLE, discovers and opens the physical transport, and resolves Bluetooth firmware strings to hardware definitions. USB platform setup and import fallback are also here. The factory imports the physical transports, not `Graphtec` or the protocol class.
- `silhouette/Transport.py` and `silhouette/BLETransport.py` provide physical byte transports.
- `silhouette/GraphtecProtocol.py` implements framing, transport I/O, transcripts and mock responses. It also contains readiness polling, safe writes and job-control helpers; it calls overridable `status()` and `supports_interrupts()` methods supplied by the cutter. Mock responses are initialized per instance.
- `silhouette/Graphtec.py` exposes `SilhouetteCameo`, which inherits `GraphtecProtocol` and implements cutter-specific status, setup, geometry and plotting.

The cutter initializes protocol state, then constructs `DeviceConnectionFactory` and calls `connect()` with all selectors. BLE selectors take precedence over an RFCOMM address; otherwise the factory probes USB. The factory returns a `ConnectionResult` containing the transport, discovery hardware, raw USB device and an optional Bluetooth firmware label. For an established Bluetooth connection, the cutter sends the `FG` query using the protocol, then passes the response and transport location to `identify_bluetooth()`. The factory matches the response and logs the result; it does not send the query. An unrecognized firmware response remains unknown even if the BLE discovery name matched. `force_hardware` is applied after identification.

USB discovery is performed directly by `DeviceConnectionFactory.find_usb_device()`.

## Device definitions and compatibility

`DEVICE_TABLE` contains flat, named `DeviceDefinition` fields for hardware attributes, four capability flags and globally prioritized Bluetooth patterns. USB discovery scans the table in order using vendor/product pairs; forced model selection also uses the table. Factory and cutter hardware state is a `DeviceDefinition`, including for unknown and dummy devices. Definitions are immutable named tuples; absent optional fields are `None`. `BLUETOOTH_NAME_TO_PRODUCT_ID` is derived from the table at import time and is not regenerated after table changes. Bluetooth matching normalizes case and searches those patterns in priority order, then uses the first current table entry with the matching product ID regardless of vendor. Cutter capability checks read the selected definition's fields directly. Unknown devices use default false capabilities, even when their product ID collides with a known model. Optional fields and model-specific branches remain significant.

Compatibility with older imports is incomplete. The `DEVICE` collection has been removed from `DeviceFactory` and `Graphtec`; callers must use `DEVICE_TABLE`. The cutter's `hardware` is now an immutable `DeviceDefinition` rather than a mutable dictionary: callers must use named attributes, check optional fields for `None`, and use `_replace()` to construct modified definitions. The former product-family lists are not exposed as independent compatibility collections. Review external callers before relying on the refactor as a drop-in replacement.

Tests can patch `Graphtec.DeviceConnectionFactory` at the constructor boundary, or patch the factory's module-level USB and transport dependencies and its `connect()` or `find_usb_device()` methods. Protocol framing uses instance methods in `GraphtecProtocol`; its mock-response mappings and prefixes are instance state. Existing tests that patched removed `Graphtec` helpers or class-level mock hooks need to target the current implementation instead.

## Ownership and failure cleanup

On success, the caller owns `ConnectionResult.transport`; `dev` is the associated raw USB device. RFCOMM owns its socket and BLE owns its connection and worker. Close the transport when finished. `USBTransport.close()` is currently a no-op and does not guarantee that a successful macOS raw handle has been explicitly closed. `SilhouetteCameo.__del__` closes its transport and its command transcript.

On failed construction, transport implementations attempt to clean up partial RFCOMM/BLE connections. The factory closes a macOS USB handle if interface claim or transport wrapping fails. If later cutter initialization fails, the cutter closes the acquired transport and separately closes the macOS USB handle; cleanup errors are suppressed to preserve the original failure. The factory does not own the transcript. These paths have mocked tests, not native platform or hardware validation.
