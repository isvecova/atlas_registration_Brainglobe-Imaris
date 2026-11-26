
'''
Author: Iva Svecova (svecovaiva01@gmail.com), 2026
Licensed under the Creative Commons Attribution 4.0 (CC BY 4.0) — see <https://creativecommons.org/licenses/by/4.0/>
May be used, modified, and redistributed, provided attribution to the author is retained.
Supplied “as is”, without warranties or liability.
'''


# ============== PARAMETERS TO SPECIFY BEFORE RUNNING THE SCRIPT: ==============

# Specify the default channel number (0 = first channel, 1 = second) to rescale. This can be changed in the GUI prompt when the script is run.
channel_default = 0

# Specify the target voxel size in micrometers (um) for rescaling the image. The image will be rescaled to have isotropic voxels of this size.
target_voxel_size = 20

# Timepoint to process (first timepoint is 0 - use if there is only one):
timepoint = 0

# Resolution level to load from the Imaris file (0 is the highest resolution, 1 is the next lower resolution, etc.):
resolution_level = 2



# ============== Library import ==============

from pathlib import Path

from tkinter import Tk, filedialog, messagebox, simpledialog
import h5py
import tifffile
import skimage

# Custom library:
import imaris_hdf5_io as ims_io



# ============== Code ==============

def rescale_ims_file(ims_path, channel):
    # Open the Imaris file with h5py instead of Bio-Formats.
    with h5py.File(ims_path, "r") as ims_file:
        # Check that the requested channel exists at the selected timepoint and resolution level.
        channel_group = f"/DataSet/ResolutionLevel {resolution_level}/TimePoint {timepoint}/Channel {channel}"
        if channel_group not in ims_file:
            raise ValueError(
                f"Channel {channel} is unavailable at resolution level {resolution_level}, timepoint {timepoint}."
            )

        # Load the lower resolution image data from the specified channel.
        img_orig = ims_io.load_image(ims_file, timepoint, channel, resolution_level)

        # Extract the voxel sizes of the loaded image from its dimensions and physical extents.
        nZ, nY, nX = img_orig.shape
        voxel_size_x, voxel_size_y, voxel_size_z = ims_io.calculate_voxel_size(ims_file, nX, nY, nZ)
    print(f"Original voxel sizes (xyz): {voxel_size_x:.2f} x {voxel_size_y:.2f} x {voxel_size_z:.2f} um")

    # Calculate the scaling factors for rescaling in the image array's Z, Y, X axis order.
    scaling_factor_zyx = (
        voxel_size_z / target_voxel_size,
        voxel_size_y / target_voxel_size,
        voxel_size_x / target_voxel_size,
    )
    # Rescale the image using the calculated scaling factors.
    img_rescaled = skimage.transform.rescale(
        img_orig, scaling_factor_zyx, anti_aliasing=True, preserve_range=True
    )

    # Calculate the final voxel sizes after rescaling using the actual output dimensions.
    final_voxel_size_z = voxel_size_z * (nZ / img_rescaled.shape[0])
    final_voxel_size_y = voxel_size_y * (nY / img_rescaled.shape[1])
    final_voxel_size_x = voxel_size_x * (nX / img_rescaled.shape[2])
    print(f"Final voxel sizes (xyz): {final_voxel_size_x:.2f} x {final_voxel_size_y:.2f} x {final_voxel_size_z:.2f} um")

    # Use the source image directory and create a downsampled folder if needed.
    out_dir = ims_path.parent / "downsampled"
    out_dir.mkdir(exist_ok=True)

    # Save the rescaled image as a TIFF file with ImageJ metadata, using the source filename without its extension.
    tifffile.imwrite(
        out_dir / f"processed_{ims_path.stem}.tif",
        img_rescaled.astype("uint16"),
        imagej=True,
        resolution=(1 / final_voxel_size_x, 1 / final_voxel_size_y),
        metadata={"spacing": final_voxel_size_z, "unit": "um", "axes": "ZYX"},
    )


def main():
    # Hide the main Tk window so only the input dialogs are shown.
    root = Tk()
    root.withdraw()
    try:
        # Ask whether to process one Imaris file or search a folder and its subfolders.
        batch = messagebox.askyesnocancel(
            "Imaris rescaling",
            "Process all .ims files in a folder and its subfolders?\n\n"
            "Choose Yes for a folder or No for a single .ims file.",
            parent=root,
        )
        if batch is None:
            return 0

        # Prompt the user to select the Imaris .ims file or folder to process.
        if batch:
            selection = filedialog.askdirectory(parent=root, title="Select a folder to search for .ims files")
        else:
            selection = filedialog.askopenfilename(
                parent=root, title="Open Imaris data file", filetypes=(("Imaris .ims files", "*.ims"),)
            )
        if not selection:
            return 0

        # Ask once for the autofluorescence channel to use for every selected file.
        channel = simpledialog.askinteger(
            "Autofluorescence channel",
            "Enter the autofluorescence channel number (0 = first channel, 1 = second).",
            parent=root,
            initialvalue=channel_default,
            minvalue=0,
        )
        if channel is None:
            return 0
    finally:
        root.destroy()

    # Convert the selection to a Path and collect .ims files recursively in folder mode.
    selected_path = Path(selection)
    if batch:
        ims_paths = sorted(
            path for path in selected_path.rglob("*") if path.suffix.lower() == ".ims" and path.is_file()
        )
    else:
        ims_paths = [selected_path]
    if not ims_paths:
        print(f"No .ims files found in {selected_path} or its subfolders.")
        return 0

    # Process each file in turn and report failures so the rest of the batch can continue.
    failed = 0
    for index, ims_path in enumerate(ims_paths, start=1):
        print(f"[{index}/{len(ims_paths)}] Processing {ims_path} (channel {channel})")
        try:
            rescale_ims_file(ims_path, channel)
        except (OSError, KeyError, TypeError, ValueError) as exc:
            failed += 1
            print(f"Failed to process {ims_path}: {exc}")

    print(f"Processed {len(ims_paths) - failed} of {len(ims_paths)} .ims files.")
    return int(failed > 0)


if __name__ == "__main__":
    raise SystemExit(main())
