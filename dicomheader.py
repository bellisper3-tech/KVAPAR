import pydicom
import tkinter as tk
from tkinter import filedialog

def display_dicom_info(dicom_file):
    """Display header information of the given DICOM file."""
    ds = pydicom.dcmread(dicom_file)
    print(ds)
    pixel_spacing = ds.PixelSpacing
    slice_thickness = ds.SliceThickness

    # Calculate voxel dimensions
    if len(pixel_spacing) == 2:
        pixel_width = float(pixel_spacing[0])
        pixel_height = float(pixel_spacing[1])
        voxel_volume = pixel_width * pixel_height * float(slice_thickness)

        print(f"Pixel Width: {pixel_width} mm")
        print(f"Pixel Height: {pixel_height} mm")
        print(f"Slice Thickness: {slice_thickness} mm")
        print(f"Voxel Volume: {voxel_volume} mm³")

def main():
    root = tk.Tk()
    root.withdraw()  # Hide the main window

    dicom_file = filedialog.askopenfilename(
        title="Select a DICOM file",
        filetypes=[("DICOM files", "")]
    )

    if dicom_file:
        display_dicom_info(dicom_file)
    else:
        print("No file selected.")

if __name__ == "__main__":
    main()
