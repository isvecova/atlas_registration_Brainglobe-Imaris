# Python rescaling script

[`00_alternative_rescale_script.py`](../00_alternative_rescale_script.py) extracts the autofluorescence channel from Imaris `.ims` files and rescales the images to prepare them for atlas registration. It is an alternative to the [ImageJ/Fiji macros](00_rescaleMacro_documentation.md) for files that Bio-Formats fails to open, including affected Imaris 11 files with a saved workflow. The script uses `h5py` to read image data directly from the `.ims` file. [Imaris 11.1 release notes, bug 57931](https://imaris.oxinst.com/support/imaris-release-notes/imaris-11-1-0)

## Setup

Use a Python environment with Tkinter and access to a graphical desktop for the file and channel dialogs. You can use the [repository's BrainGlobe environment](../README.md#installation). Keep [`imaris_hdf5_io.py`](../imaris_hdf5_io.py) beside the script.

Install the Python dependencies from a terminal with your environment active.

```bash
python -m pip install h5py pandas scikit-image tifffile
```

## Settings

Edit the parameters at the top of the script if your atlas or dataset requires different settings.

| Setting | Default | What it controls |
| --- | --- | --- |
| `target_voxel_size` | `20` | Target voxel size in µm for each axis. Set this to match your atlas. |
| `resolution_level` | `2` | Imaris pyramid level to load. Level `0` is the highest resolution. Choose a level present in every file you want to process. |
| `timepoint` | `0` | Timepoint to load. Use `0` for the first or only timepoint. |
| `channel_default` | `0` | Autofluorescence channel number prefilled in the dialog. You can change it each time you run the script. |

## Run the script

From the repository folder, run the following command.

```bash
python 00_alternative_rescale_script.py
```

1. Choose **No** to select one `.ims` file or **Yes** to select a folder. In folder mode, the script searches the selected folder itself and all its subfolders.
2. Enter the autofluorescence channel number. Channel `0` is the first channel and channel `1` is the second. The script uses the entered number for every file in the batch. If the channel order differs among your files, run them in separate groups.
3. Check the terminal for the processing summary. If a file lacks the requested channel at the configured resolution level and timepoint, the script reports the file and continues with the rest of the batch.

## Output

For an input such as `sample.ims`, the script saves a single-channel 16-bit TIFF at `downsampled/processed_sample.tif` inside the folder that contains the input. Rerunning the script for the same input replaces that TIFF.

Open the TIFF in Napari for [BrainGlobe registration](../README.md#registration-manually-in-napari--brainglobe). Use the final X, Y, and Z voxel sizes printed in the terminal when configuring registration. These can differ slightly from the target because the output dimensions are rounded to whole voxels.
