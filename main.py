import pydicom.config
pydicom.config.have_gdcm = False
pydicom.config.have_pylibjpeg = False
pydicom.config.have_pylibjpeg_ls = False

import traceback
from sortfile import select_folder, sort_dicom_files
from mainCode import DicomController

if __name__ == "__main__":
    try:
#ovo je za rad
        dcim = DicomController()
        dcim.start_up()
    except Exception as ex:
        traceback.print_exc()

