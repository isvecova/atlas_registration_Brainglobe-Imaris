# Import libraries

import h5py
import pandas as pd


# Generic function to load data from HDF5 file

def get_hdf5_node(h5file, path):
    """Return the HDF5 object at path, starting from the file root."""
    node = h5file["/"]
    parts = [part for part in path.split("/") if part]

    for level, name in enumerate(parts, start=1):
        parent_path = node.name

        if not isinstance(node, h5py.Group):
            raise TypeError(
                f"Cannot look up {name!r} at level {level} because "
                f"{parent_path!r} must be a group to contain child nodes."
            )

        try:
            node = node[name]
        except KeyError as exc:
            raise KeyError(
                f"{name!r} at level {level} "
                f"inside group {parent_path!r} probably doesn't exist."
            ) from exc

    return node


def load_data(h5file, path):
    """Load data from the specified path in the HDF5 file."""
    try:
        data = get_hdf5_node(h5file, path)
        # print(f"Data loaded successfully from {path}. Shape: {data.shape}, Dtype: {data.dtype}")
        return data
    except KeyError as e:
        print(f"Error loading data: {e}")
        return None


def load_attribute(h5file, path, attribute_name):
    """Load a specific attribute from the specified path in the HDF5 file."""
    try:
        node = get_hdf5_node(h5file, path)
        if attribute_name in node.attrs:
            return node.attrs[attribute_name]
        else:
            raise KeyError(f"Attribute {attribute_name!r} not found at {path}.")
    except KeyError as e:
        print(f"Error loading attribute: {e}")
        return None



# Image data loading

def load_image(h5file, tp, ch, resolutionLevel):
    """Load image data for the specified time point, channel, and resolution level."""
    root_path = f"/DataSet/ResolutionLevel {resolutionLevel}/TimePoint {tp}/Channel {ch}"
    path = f"{root_path}/Data"

    sizeX = load_attribute(h5file, root_path, "ImageSizeX")
    sizeX = int(b"".join(sizeX).decode("utf-8"))
    sizeY = load_attribute(h5file, root_path, "ImageSizeY")
    sizeY = int(b"".join(sizeY).decode("utf-8"))
    sizeZ = load_attribute(h5file, root_path, "ImageSizeZ")
    sizeZ = int(b"".join(sizeZ).decode("utf-8"))

    padded_image = load_data(h5file, path)
    image = padded_image[:sizeZ, :sizeY, :sizeX]
    
    return image



# Spots data loading

def load_points_stats(h5file, points_root="Scene8/Content/Points0"):
    """Load points data from the HDF5 file."""

    df_types = pd.DataFrame(load_data(h5file, f"{points_root}/StatisticsType")[:])
    df_values = pd.DataFrame(load_data(h5file, f"{points_root}/StatisticsValue")[:])

    # Decode measurement names
    df_types["Name"] = df_types["Name"].str.decode("utf-8").str.rstrip("\x00")
    df_types["Unit"] = df_types["Unit"].str.decode("utf-8").str.rstrip("\x00")

    # Attach measurement names to values
    # Each row corresponds to one measurement for one Spot
    df_stats = df_values.merge(
        df_types[["ID", "Name", "Unit"]],
        left_on="ID_StatisticsType",
        right_on="ID",
        how="left",
    )

    # Pivot: one row per Spot, one column per measurement
    df_stats_wide = df_stats.pivot_table(
        index="ID_Object",
        columns="Name",
        values="Value",
        aggfunc="first",
    )

    df_stats_wide = df_stats_wide.drop(index=-1, errors="ignore")
    df_stats_wide = df_stats_wide.dropna(axis=1, how="all")

    return df_stats_wide



def load_points_labels(h5file, points_root="Scene8/Content/Points0"):
    """Load label sets and their corresponding object IDs and label values."""

    label_sets = load_data(h5file, f"{points_root}/LabelSets")[:]
    object_ids = load_data(h5file, f"{points_root}/LabelSetObjectIDs")["IDObject"][:]
    label_ids = load_data(h5file, f"{points_root}/LabelSetLabelIDs")["IDLabel"][:]
    label_values = load_data(h5file, f"{points_root}/LabelValues")["LabelValue"][:]

    # Decode label names
    label_names = [
        value.decode("utf-8").rstrip("\x00")
        for value in label_values
    ]

    # Assign labels to object IDs
    records = []
    start_object = 0
    start_label = 0

    for label_set in label_sets:
        end_object = int(label_set["EndObjectIDs"])
        end_label = int(label_set["EndLabelIDs"])

        labels_in_set = label_ids[start_label:end_label]

        if len(labels_in_set) != 1:
            raise ValueError(
                "Unexpected label structure: multiple labels in one set."
            )

        label_id = int(labels_in_set[0])
        class_name = label_names[label_id]

        for obj_id in object_ids[start_object:end_object]:
            records.append({
                "ID_Object": int(obj_id),
                "ClassID": label_id,
                "Classification": class_name,
            })

        start_object = end_object
        start_label = end_label

    df_classifications = pd.DataFrame(records)
    df_classifications = df_classifications.set_index("ID_Object")

    return df_classifications



def load_points(h5file, points_root="Scene8/Content/Points0"):
    """Load points data, including statistics and labels."""
    df_stats = load_points_stats(h5file, points_root)
    df_labels = load_points_labels(h5file, points_root)

    # Merge statistics and labels on object ID
    df_full = df_stats.merge(
        df_labels,
        left_index=True,
        right_on="ID_Object",
        how="left",
    )

    return df_full



# Load metadata about image extends

def load_image_extents(h5file):
    """Load image extents from the HDF5 file."""

    path = "/DataSetInfo/Image"
    group = load_data(h5file, path)

    extents = {
        key: float(b"".join(group.attrs[key]).decode("utf-8"))
        for key in ["ExtMin0", "ExtMin1", "ExtMin2", "ExtMax0", "ExtMax1", "ExtMax2"]
    }

    extends_renaming = {
        "ExtMin0": "minX",
        "ExtMin1": "minY",
        "ExtMin2": "minZ",
        "ExtMax0": "maxX",
        "ExtMax1": "maxY",
        "ExtMax2": "maxZ"
    }

    return {extends_renaming[key]: value for key, value in extents.items()}



# Load metadata about image extends

def calculate_voxel_size(h5file, nX, nY, nZ):
    """Calculate voxel size based on image extents and dimensions."""
    extents = load_image_extents(h5file)

    voxel_size_x = (extents["maxX"] - extents["minX"]) / nX
    voxel_size_y = (extents["maxY"] - extents["minY"]) / nY
    voxel_size_z = (extents["maxZ"] - extents["minZ"]) / nZ

    return voxel_size_x, voxel_size_y, voxel_size_z
