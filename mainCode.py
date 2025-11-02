import ctypes
import traceback
import datetime
import PIL.ImageDraw as ImageDraw
import PyQt5
import SimpleITK as sitk
import pydicom
import scipy.ndimage as ndi
from PIL import Image
from PyQt5 import QtCore, QtGui, QtWidgets
from WheelWidget import MainWidget
from untitled import Ui_MainWindow
import sys
from PyQt5.QtWidgets import QMainWindow
import os
import csv
import numpy as np
from sortfile import select_folder, sort_dicom_files
from PyQt5.QtWidgets import QMessageBox, QApplication
from q_param_utilities import calculate_suv
from q_param_utilities import calculate_mtv
from q_param_utilities import calculate_sul
from q_param_utilities import calculate_tlg

awareness = ctypes.c_int()
errorCode = ctypes.windll.shcore.SetProcessDpiAwareness(2)
ctypes.windll.user32.SetProcessDPIAware()

os.environ["QT_AUTO_SCREEN_SCALE_FACTOR"] = "2"
if hasattr(QtCore.Qt, 'AA_EnableHighDpiScaling'):
    PyQt5.QtWidgets.QApplication.setAttribute(
        QtCore.Qt.AA_EnableHighDpiScaling, True)

if hasattr(QtCore.Qt, 'AA_UseHighDpiPixmaps'):
    PyQt5.QtWidgets.QApplication.setAttribute(
        QtCore.Qt.AA_UseHighDpiPixmaps, True)

class DicomController(object):

    def __init__(self):
        self.pixels = None
        self.pixels_ct = None
        self.main_window_ui = None
        self.points = None
        self.current_file_name = None
        self.current_file_name_ct = None
        self.new_name = None
        self.extension = None
        self.extension_ct = None
        self.filename = None
        self.filename_ct = None
        self.base = None
        self.base_ct = None
        self.filepath = None
        self.filepath_ct = None
        self.seg_man = None
        self.curr_segmented = None
        self.num_of_segments = None
        self.num_of_segments_ct = None
        self.segmented_pdws = None
        self.pdw = None
        self.pdw1 = None
        self.pdw2 = None
        self.pdw_ct = None
        self.cdireleas = None
        self.cidmotion = None
        self.cdipress = None
        self.select_dicom = None
        self.widgets = None
        self.is_last = False
        self.is_first = False
        self.acquisitionTime = {}
        self.acquisitionTime2 = {}
        self.wholeBody = {}
        self.not_bold_text = 0  # da mi ne bi ponavljao tekst beli, da se samo jednom pise tekst i da se ispisu slajsevi indeks
        self.slice_index = 0
        self.number_of_slice = 0
        self.text_overlay = None
        self.voxel_volume = 82.94

    def after_processing(self, main_window):
        """ Sets up the UI by adding components
            to the main window.

        Arguments:
            main_window (QMainWindow): The main window on                                        which we add all
                                       the components.
        """

        self.widgets = [main_window]
        icon = QtGui.QIcon()
        icon.addPixmap(QtGui.QPixmap("etf_logo.ico"), QtGui.QIcon.Normal, QtGui.QIcon.Off)
        main_window.setWindowIcon(icon)
        self.main_window_ui = Ui_MainWindow()
        self.main_window_ui.setupUi(main_window)

        self.widgets.append(self.main_window_ui.menuMenu.actions()[0])
        self.widgets.append(self.main_window_ui.save_button)
        self.widgets.append(self.main_window_ui.actionmanualROI)
        self.widgets.append(self.main_window_ui.actionclear)
        self.connect_methods()
        self.main_window_ui.save_button.setDisabled(True)
        self.main_window_ui.actionclear.setDisabled(True)
        self.main_window_ui.actionmanualROI.setDisabled(True)

        self.select_dicom = False
        QtCore.QMetaObject.connectSlotsByName(main_window)

    def clear_figures(self):
        """ Clears all three figures """
        self.main_window_ui.overlay_image.axs_overlay_image.clear()
        self.main_window_ui.overlay_image.draw()
        self.main_window_ui.overlay_image_2.axs_overlay_image.clear()
        self.main_window_ui.overlay_image_2.draw()
        self.main_window_ui.overlay_image_3.axs_overlay_image.clear()
        self.main_window_ui.overlay_image_3.draw()

    def connect_methods(self):
        self.main_window_ui.horizontalSlider.setEnabled(False)
        self.main_window_ui.horizontalSlider_2.setEnabled(False)
        self.main_window_ui.save_button.clicked.connect(self.save_regions)
        self.main_window_ui.menuMenu.actions()[0].triggered.connect(self.load_first_image)  # radi
        self.main_window_ui.menuMenu.actions()[1].triggered.connect(self.restart_workspace)  # radi
        self.main_window_ui.menuMenu.actions()[2].triggered.connect(self.show_info)  # radi
        self.main_window_ui.menuMenu.actions()[3].triggered.connect(self.save_excel)  # radi
        self.main_window_ui.menuMenu.actions()[4].triggered.connect(self.exxit)  # radi
        self.main_window_ui.actionmanualROI.toggled.connect(self.toggle_manual)  # radi
        self.main_window_ui.actionclear.triggered.connect(self.clear_roi)  # radi
        self.main_window_ui.checkBox.stateChanged.connect(self.enable_sliders)  # 888
        self.main_window_ui.checkBox_2.stateChanged.connect(self.enable_sliders)  # 888
        self.main_window_ui.tabWidget.currentChanged.connect(self.on_tab_changed)
        # Povezivanje slider-a sa funkcijama za promenu Window Width i Window Level
        self.main_window_ui.horizontalSlider.valueChanged.connect(self.update_window_level)
        self.main_window_ui.horizontalSlider_2.valueChanged.connect(self.update_window_width)  # 888

        self.main_window_ui.genderW.setAttribute(QtCore.Qt.WA_TransparentForMouseEvents)
        self.main_window_ui.genderW.setFocusPolicy(QtCore.Qt.NoFocus)

        self.main_window_ui.genderM.setAttribute(QtCore.Qt.WA_TransparentForMouseEvents)
        self.main_window_ui.genderM.setFocusPolicy(QtCore.Qt.NoFocus)

        self.cdipress = self.main_window_ui.overlay_image.overlay_image_canvas.mpl_connect('button_press_event',
                                                                                           self.on_mouse_press)
        self.cidmotion = self.main_window_ui.overlay_image.overlay_image_canvas.mpl_connect(
            'motion_notify_event', self.on_mouse_moved)
        self.cdireleas = self.main_window_ui.overlay_image.overlay_image_canvas.mpl_connect('button_release_event',

                                                                                            self.on_mouse_release)
        self.tab_with_images = self.main_window_ui.tabWidget.widget(1)

    def reset_image(self):
        """Vrati sliku na početno stanje."""
        self.main_window_ui.overlay_image.show_img(self.original_image1)
        self.main_window_ui.overlay_image.draw()
        self.main_window_ui.overlay_image_2.show_img(self.original_image2)
        self.main_window_ui.overlay_image_2.draw()

    def on_tab_changed(self, index):
        """Proverava da li je tab sa slikama aktivan i resetuje slike ako nije."""
        if index != self.main_window_ui.tabWidget.indexOf(
                self.tab_with_images):
            self.reset_image()

    def enable_sliders(self, state):
        # Provera da li su sva polja popunjena

        if not self.main_window_ui.step.text() or not self.main_window_ui.value.text() \
                or not self.main_window_ui.range_id1.text() or not self.main_window_ui.range_id2.text() \
                or not self.main_window_ui.step_2.text() or not self.main_window_ui.value_2.text() \
                or not self.main_window_ui.range_2_id1.text() or not self.main_window_ui.range_2_id2.text():
            # Prikazivanje poruke ako neki parametar nedostaje
            msg = QMessageBox()
            msg.setIcon(QMessageBox.Warning)
            msg.setText("Unesi sve parametre!")
            msg.setWindowTitle("Greška")
            msg.exec_()
            return  # Prekid funkcije dok korisnik ne unese sve parametre

        # Preuzimanje vrednosti i konvertovanje u integer nakon što su svi parametri uneti
        step = int(self.main_window_ui.step.text())
        value = int(self.main_window_ui.value.text())
        range_id1 = int(self.main_window_ui.range_id1.text())
        range_id2 = int(self.main_window_ui.range_id2.text())
        step_2 = int(self.main_window_ui.step_2.text())
        value_2 = int(self.main_window_ui.value_2.text())
        range_2_id1 = int(self.main_window_ui.range_2_id1.text())
        range_2_id2 = int(self.main_window_ui.range_2_id2.text())

        # Postavljanje slidera u zavisnosti od checkbox-ova
        if self.main_window_ui.checkBox.isChecked() and not self.main_window_ui.checkBox_2.isChecked():
            self.main_window_ui.horizontalSlider.setEnabled(True)
            self.main_window_ui.horizontalSlider_2.setEnabled(True)
            self.current_image1 = self.main_window_ui.overlay_image
        elif self.main_window_ui.checkBox_2.isChecked() and not self.main_window_ui.checkBox.isChecked():
            self.main_window_ui.horizontalSlider.setEnabled(True)
            self.main_window_ui.horizontalSlider_2.setEnabled(True)
            self.current_image2 = self.main_window_ui.overlay_image_2
        elif self.main_window_ui.checkBox.isChecked() and self.main_window_ui.checkBox_2.isChecked():
            # Dodatna provera da oba atributa budu inicijalizovana

            self.main_window_ui.horizontalSlider.setEnabled(True)
            self.main_window_ui.horizontalSlider_2.setEnabled(True)
            self.current_image1 = self.main_window_ui.overlay_image
            self.current_image2 = self.main_window_ui.overlay_image_2

        else:
            self.main_window_ui.horizontalSlider.setEnabled(False)
            self.main_window_ui.horizontalSlider_2.setEnabled(False)
            self.reset_image()

        # Postavite osetljivost slidera (korak)
        self.main_window_ui.horizontalSlider.setSingleStep(step_2)
        self.main_window_ui.horizontalSlider_2.setSingleStep(step)

        self.main_window_ui.horizontalSlider.setValue(value_2)  # Početna vrednost
        self.main_window_ui.horizontalSlider_2.setValue(value)  # Početna vrednost

        # Postavite minimalnu i maksimalnu vrednost slidera
        self.main_window_ui.horizontalSlider.setRange(range_id1, range_id2)
        self.main_window_ui.horizontalSlider_2.setRange(range_2_id1, range_2_id2)

    def update_window_level(self):
        """Ažurira Window Level na osnovu vrednosti slider-a."""

        WL = self.main_window_ui.horizontalSlider.value()
        WW = self.main_window_ui.horizontalSlider_2.value()
        #print(f'Updating Window Level: WL={WL}, WW={WW}')  # Debug print
        self.update_image(WL, WW)

    def update_window_width(self):
        """Ažurira Window Width na osnovu vrednosti slider-a."""

        WL = self.main_window_ui.horizontalSlider.value()
        WW = self.main_window_ui.horizontalSlider_2.value()
        #print(f'Updating Window Width: WL={WL}, WW={WW}')  # Debug print
        self.update_image(WL, WW)

    def update_image(self, WL, WW):
        """Ažurira sliku sa datim Window Level i Window Width vrednostima."""
        if self.main_window_ui.checkBox.isChecked():
            WL = self.main_window_ui.horizontalSlider.value()
            WW = self.main_window_ui.horizontalSlider_2.value()
            #print(f'Updating Image with WL={WL}, WW={WW}')  # Debug print
            windowed_image = self.apply_window_level(np.copy(self.pdw1), WL, WW)
            self.current_image1.show_img(windowed_image)
            self.current_image1.draw()

        if self.main_window_ui.checkBox_2.isChecked():
            WL = self.main_window_ui.horizontalSlider.value()
            WW = self.main_window_ui.horizontalSlider_2.value()
            #print(f'Updating Image with WL={WL}, WW={WW}')  # Debug print
            windowed_image = self.apply_window_level(np.copy(self.pdw2), WL, WW)
            self.current_image2.show_img(windowed_image)
            self.current_image2.draw()

    def apply_window_level(self, image, WL, WW):
        """Primeni Window Level i Window Width na sliku."""
        min_intensity = WL - (WW / 2)
        max_intensity = WL + (WW / 2)
        #print(f'WW: {WW}, WL: {WL}, min_intensity: {min_intensity}, max_intensity: {max_intensity}')
        clipped_image = np.clip(image, min_intensity, max_intensity)
        windowed_image = (clipped_image - min_intensity) / (max_intensity - min_intensity) * 255
        return windowed_image.astype(np.uint8)

    def restart_workspace(self):
        self.main_window_ui.actionmanualROI.setChecked(False)
        _translate = QtCore.QCoreApplication.translate
        self.pdw = []
        self.pdw_ct = []
        self.main_window_ui.actionmanualROI.setChecked(False)
        self.segmented_pdws = []
        self.clear_figures()
        # self.main_window_ui.load_button.setDisabled(False) radi
        self.main_window_ui.menuMenu.actions()[0].setDisabled(False)
        self.num_of_segments = 0
        self.num_of_segments_ct = 0
        # self.main_window_ui.loaded_path.clear() radi

        self.main_window_ui.actionmanualROI.setDisabled(True)
        self.main_window_ui.actionclear.setDisabled(True)
        self.main_window_ui.save_button.setDisabled(True)
        """ self.main_window_ui.as_button.setDisabled(True)"""
        # self.main_window_ui.next_subject_button.setDisabled(True) radi
        self.main_window_ui.overlay_image.axs_overlay_image.clear()
        self.main_window_ui.overlay_image_2.axs_overlay_image.clear()
        self.main_window_ui.overlay_image_3.axs_overlay_image.clear()

        # Set the background color to black
        # Set the background color to black
        self.main_window_ui.overlay_image.set_background_color('black')
        self.main_window_ui.overlay_image_2.set_background_color('black')
        self.main_window_ui.overlay_image_3.set_background_color('black')

        self.seg_man = []
        self.curr_segmented = []
        # self.main_window_ui.loaded_path.setText(_translate("main_window", "Choose file")) radi
        self.is_last = False
        self.is_first = False
        self.set_empty_calculations()
        self.patientName = ""
        self.patientAge = -1
        self.studyDate = ""
        self.modality = ""
        self.modality_ct = ""
        self.dose = -1
        self.RescaleSlope= 0
        self.DoseCF = 0
        self.AcquisitionDate = ""
        self.AcquisitionNumber = -1
        self.AcquisitionTime = ""
        self.ActualFrameDuration = -1
        self.CollimatorType = ""
        self.DateOfLastCalibration = ""
        self.DecayCorrection = ""
        self.DecayFactor = ""
        self.DeviceSerialNumber = ""
        self.DoseCalibrationFactor = ""
        self.ImageOrientationPatient = ""
        self.ImagePositionPatient = ""
        self.ImageType = ""
        self.InstitutionAddress = ""
        self.InstitutionName = ""
        self.InstitutionalDepartmentName = ""
        self.Manufacturer = ""
        self.ManufacturerModelName = ""
        self.NumberOfSlices = ""
        self.PatientBirthDate = ""
        self.PatientID = ""
        self.PatientPosition = ""
        self.PatientSex = ""
        self.PatientWeight = ""
        self.StudyID = ""
        self.StudyTime = ""
        self.TimeOfLastCalibration = ""
        self.BodyPartExamined = ""
        self.DistanceSourceToDetector = ""
        self.DistanceSourceToPatient = ""
        self.Exposure = ""
        self.ExposureTime = ""
        self.GeneratorPower = ""
        self.SoftwareVersions = ""
        self.XRayTubeCurrent = ""

        self.main_window_ui.overlay_image.fig_overlay.texts.clear()
        self.main_window_ui.overlay_image.draw()
        self.main_window_ui.overlay_image_2.fig_overlay.texts.clear()
        self.main_window_ui.overlay_image_2.draw()
        self.main_window_ui.overlay_image_3.fig_overlay.texts.clear()
        self.main_window_ui.overlay_image_3.draw()
        self.main_window_ui.doseInput.setText("")
        self.main_window_ui.heightInput.setText("")
        self.main_window_ui.suvThreshold_2.setText("")
        self.main_window_ui.weightInput.setText("")

        self.main_window_ui.step.setText("")
        self.main_window_ui.value.setText("")
        self.main_window_ui.range_id1.setText("")
        self.main_window_ui.range_id2.setText("")
        self.main_window_ui.step_2.setText("")
        self.main_window_ui.value_2.setText("")
        self.main_window_ui.range_2_id1.setText("")
        self.main_window_ui.range_2_id2.setText("")

    def read_dicom_header(self, ds):
        # Extract all header information
        header_info = {}
        for element in ds:
            tag = element.tag
            value = element.value
            header_info[tag] = value

        return header_info
        # ovaj deo je za sortiranje

    def sort_dicom(self):
        source_folder = select_folder()
        if source_folder:
            sort_dicom_files(source_folder)

    def read_dicom_files_in_folder(self, folder):
        files = os.listdir(folder)
        pet_slices = []
        ct_slices = []
        for file in files:
            file_path = os.path.join(folder, file)
            try:
                dicom = pydicom.dcmread(file_path, stop_before_pixels=True)
                modality = dicom.Modality
                image = sitk.ReadImage(file_path, sitk.sitkFloat32)
                if modality == 'CT':
                    ct_slices.append(file_path)
                elif modality == 'PT':
                    desc = getattr(dicom, 'SeriesDescription', None)
                    if desc is None or ('PET' in desc and 'Uncorrected' not in desc):
                        pet_slices.append(file_path)
                    else:
                        print(f"Skipped {file_path}, description:{desc}")

            except:
                continue
        return ct_slices, pet_slices

    def load_first_image(self):

        self.not_bold_text = 0
        load_success = False
        _translate = QtCore.QCoreApplication.translate
        try:
            filepath, _ = QtWidgets.QFileDialog.getOpenFileName()
            if not filepath:
                return
            self.ctFiles, self.ptFiles = self.read_dicom_files_in_folder(os.path.dirname(filepath))
            self.currentIndexPT = len(self.ptFiles) // 2
            self.currentIndexCT = len(self.ctFiles) // 2
            self.number_of_slice = len(self.ctFiles)
            self.filepath = self.ptFiles[self.currentIndexPT]
            self.pdw = []
            data = pydicom.dcmread(self.filepath)
            self.RescaleSlope = data.RescaleSlope
            #print("bitnooooooo", self.RescaleSlope)
            #print(data)
            self.pdw1 = data.pixel_array
            self.original_image1 = np.copy(self.pdw1)
            self.load_scan_info(data)
            #print(data.dir())
            #print(data.file_meta)
            #print(f'SliceLocation:{data.SliceLocation}')
            #print(f'ImageIndex:{data.ImageIndex}')
            #print(f'SeriesNumber:{data.SeriesNumber}')
            #print(f'Columns:{data.Columns}')
            #print(f'AcquisitionTime:{data.AcquisitionTime}')
            #print(f'AcquisitionNumber:{data.AcquisitionNumber}')
            #print(f'StudyInstanceUID:{data.StudyInstanceUID}')
            data = data.pixel_array

            places = np.where(data != 0)
            #print(data[places])

            zoom = int(1008 / data.shape[1])

            new_data = ndi.zoom(data, zoom=zoom, order=1)
            new_data[new_data < 0] = 0
            new_data.astype(np.int16)
            self.pdw = new_data
            self.pixels = self.pdw
            load_success = True


        except Exception as ex:
            msg = QtWidgets.QMessageBox()
            msg.setIcon(QtWidgets.QMessageBox.Critical)
            msg.setText("Invalid selection!")
            msg.setInformativeText('')
            msg.setWindowTitle("Error")
            msg.exec_()

        if load_success:
            self.slice_index = self.currentIndexPT + 1
            self.not_bold_text += 1
            base, filename = os.path.split(self.filepath)
            self.base = base
            self.filename = filename
            extension = os.path.splitext(filename)[-1].lower()
            self.extension = extension
            """ self.main_window_ui.as_button.setDisabled(False)"""
            self.main_window_ui.actionmanualROI.setDisabled(False)
            self.main_window_ui.overlay_image.show_img(self.pdw)
            self.main_window_ui.overlay_image.draw()
            self.main_window_ui.menuMenu.actions()[0].setDisabled(True)
            self.num_of_segments = 0
            self.current_file_name = filename
            #print(filename)
            self.display_info_on_overlay(self.get_info(), 1)
            self.load_first_imagect(self.currentIndexCT)
            self.load_hybrid_image()

    def set_voxel_volume(self, ds):
        pixel_spacing = ds.PixelSpacing
        slice_thickness = ds.SliceThickness

        self.voxel_volume = 0
        if len(pixel_spacing) == 2:
            pixel_width = float(pixel_spacing[0])
            pixel_height = float(pixel_spacing[1])
            self.voxel_volume = pixel_width * pixel_height * float(slice_thickness)

            #print(f"Pixel Width: {pixel_width} mm")
            #print(f"Pixel Height: {pixel_height} mm")
            #print(f"Slice Thickness: {slice_thickness} mm")
            #print(self.currentIndexCT)

    def load_first_imagect(self, index):
        load_success = False
        _translate = QtCore.QCoreApplication.translate
        try:
            self.filepath_ct = self.ctFiles[index]
            filepath = self.filepath_ct
            self.currentIndexCT = index

            self.pdw_ct = []

            data = pydicom.dcmread(filepath)
            self.pdw2 = data.pixel_array
            self.original_image2 = np.copy(self.pdw2)
            self.main_window_ui.horizontalSlider.setValue(0)
            self.main_window_ui.horizontalSlider_2.setValue(10)

            #print(self.read_dicom_header(data))

            self.set_voxel_volume(data)
            self.load_scan_info(data)
            #print(data.dir())
            #print(data.file_meta)
            #print(f'StudyInstanceUID:{data.StudyInstanceUID}')
            data = data.pixel_array

            places = np.where(data != 0)
            #print(data[places])

            zoom = int(1008 / data.shape[1])
            new_data = ndi.zoom(data, zoom=zoom, order=1)
            new_data[new_data < 0] = 0
            new_data.astype(np.int16)
            self.pdw_ct = new_data
            self.pixels_ct = self.pdw_ct
            load_success = True


        except Exception as ex:
            msg = QtWidgets.QMessageBox()
            msg.setIcon(QtWidgets.QMessageBox.Critical)
            msg.setText("Invalid selection!")
            msg.setInformativeText('')
            msg.setWindowTitle("Error")
            msg.exec_()

        if load_success:
            base, filename = os.path.split(filepath)
            self.base_ct = base
            self.filename_ct = filename
            extension = os.path.splitext(filename)[-1].lower()
            self.extension_ct = extension
            self.main_window_ui.actionmanualROI.setDisabled(False)
            self.main_window_ui.overlay_image_2.show_img(self.pdw_ct)
            self.main_window_ui.overlay_image_2.draw()
            self.main_window_ui.menuMenu.actions()[0].setDisabled(True)
            self.num_of_segments_ct = 0
            self.current_file_name_ct = filename
            #print(filename)
            self.display_info_on_overlay(self.get_info_ct(), 2)

    def load_hybrid_image(self):
        load_success = False
        _translate = QtCore.QCoreApplication.translate
        try:
            data_1 = pydicom.dcmread(self.ptFiles[self.currentIndexPT]).pixel_array
            data_2 = pydicom.dcmread(self.ctFiles[self.currentIndexCT]).pixel_array

            max_shape = (max(data_1.shape[0], data_2.shape[0]), max(data_1.shape[1], data_2.shape[1]))
            img_1 = Image.fromarray(data_1)
            img_2 = Image.fromarray(data_2)
            img_1_resized = img_1.resize(max_shape[::-1])
            img_2_resized = img_2.resize(max_shape[::-1])
            data_1_resized = np.array(img_1_resized)
            data_2_resized = np.array(img_2_resized)

            # Combine pixels from both images
            hybrid_data = (
                                  data_1_resized + data_2_resized) / 2  # Adjust as needed for your specific hybridization method

            # Scale the combined data for display
            zoom = int(1008 / hybrid_data.shape[1])
            hybrid_data = ndi.zoom(hybrid_data, zoom=zoom, order=1)
            hybrid_data[hybrid_data < 0] = 0
            hybrid_data = hybrid_data.astype(np.int16)

            # Display the hybrid image on overlay_image_3
            self.main_window_ui.overlay_image_3.show_img(hybrid_data)
            self.main_window_ui.overlay_image_3.draw()

            load_success = True
        except Exception as e:
            # Handle any exceptions that may occur during the process
            msg = QtWidgets.QMessageBox()
            msg.setIcon(QtWidgets.QMessageBox.Critical)
            msg.setText("Error loading hybrid image: " + str(e))
            msg.setWindowTitle("Error")
            msg.exec_()

        if load_success:
            # Perform additional actions if the loading was successful
            # For example, enabling/disabling certain UI elements
            self.display_info_on_overlay(self.get_info_h(), 3)
            pass

    def load_scan_info(self, data):
        self.patientName = data.PatientName
        self.patientAge = data.PatientAge
        self.patientSex = data.PatientSex
        self.studyDate = datetime.datetime.strptime(data.StudyDate, "%Y%m%d").strftime("%d-%m-%Y")
        if data.Modality == "PT":
            self.modality = data.Modality
            self.dose = data[0x0054, 0x0016][0][0x0018, 0x1074].value / 1000000
            formatted_dose = "{:.2f}".format(self.dose)
            self.main_window_ui.doseInput.setText(str(formatted_dose))
            #print("Vrednost doze:", data[0x0054, 0x0016][0][0x0018, 0x1074].value)

            self.AcquisitionDate = ""
            self.AcquisitionNumber = data.AcquisitionNumber
            self.AcquisitionTime = data.AcquisitionTime
            self.ActualFrameDuration = data.ActualFrameDuration
            self.CollimatorType = data.CollimatorType
            self.DateOfLastCalibration = data.DateOfLastCalibration
            self.DecayCorrection = data.DecayCorrection
            self.DecayFactor = data.DecayFactor
            self.DeviceSerialNumber = data.DeviceSerialNumber
            self.DoseCalibrationFactor = data.DoseCalibrationFactor
            self.ImageOrientationPatient = data.ImageOrientationPatient
            self.ImagePositionPatient = data.ImagePositionPatient
            self.ImageType = data.ImageType
            self.InstitutionAddress = data.InstitutionAddress
            self.InstitutionName = data.InstitutionName
            self.InstitutionalDepartmentName = data.InstitutionalDepartmentName
            self.Manufacturer = data.Manufacturer
            self.ManufacturerModelName = data.ManufacturerModelName
            self.NumberOfSlices = data.NumberOfSlices
            self.PatientBirthDate = data.PatientBirthDate
            self.PatientID = data.PatientID
            self.PatientPosition = data.PatientPosition
            self.PatientWeight = data.PatientWeight
            self.StudyID = data.StudyID
            self.StudyTime = data.StudyTime
            self.TimeOfLastCalibration = data.TimeOfLastCalibration

            #print(data.AcquisitionDate)
            #print(data.AcquisitionNumber)
            #print(data.AcquisitionTime)
            #print(data.ActualFrameDuration)
            #print(data.CollimatorType)
            #print(data.DateOfLastCalibration)
            #print(data.DecayCorrection)
            #print(data.DecayFactor)
            #print(data.DeviceSerialNumber)
            #print(data.DoseCalibrationFactor)
            #print(data.ImageOrientationPatient)
            #print(data.ImagePositionPatient)
            #print(data.ImageType)
            #print(data.InstitutionAddress)
            #print(data.InstitutionName)
            #print(data.Manufacturer)
            #print(data.ManufacturerModelName)
            #print(data.NumberOfSlices)
            #print(data.PatientBirthDate)
            #print(data.PatientID)
            #print(data.PatientPosition)
            #print(data.PatientWeight)
            #print(data.StudyID)
            #print(data.StudyTime)
            #print(data.TimeOfLastCalibration)

        if self.patientSex == "M":
            self.main_window_ui.genderM.setChecked(True)
        else:
            self.main_window_ui.genderW.setChecked(True)

        if data.Modality == "CT":
            self.modality_ct = data.Modality
            #print(data.Modality)
            self.BodyPartExamined = data.BodyPartExamined
            self.DistanceSourceToDetector = data.DistanceSourceToDetector
            self.DistanceSourceToPatient = data.DistanceSourceToPatient
            self.Exposure = data.Exposure
            self.ExposureTime = data.ExposureTime
            self.GeneratorPower = data.GeneratorPower
            self.SoftwareVersions = data.SoftwareVersions
            self.XRayTubeCurrent = data.XRayTubeCurrent
            #print(data.BodyPartExamined)
            #print(data.DistanceSourceToDetector)
            #print(data.DistanceSourceToPatient)
            #print(data.Exposure)
            #print(data.ExposureTime)
            #print(data.GeneratorPower)
            #print(data.SoftwareVersions)
            #print(data.XRayTubeCurrent)

        #print(data.PatientName)
        #print(data.PatientAge)
        #print(data.PatientSex)
        #print(data.StudyDate)


    def update_figures(self):
        self.main_window_ui.overlay_image.axs_overlay_image.clear()
        if self.points:
            self.curr_segmented = np.copy(self.segmented_pdws)  # sets current segmented if the rois are loaded
            self.main_window_ui.overlay_image.show_img(self.curr_segmented)
        else:
            self.main_window_ui.overlay_image.show_img(self.pdw)
        self.main_window_ui.overlay_image.draw()

    def save_regions(self):
        if self.points:
            self.calculate_and_show_info(self.seg_man)
        else:
            self.set_empty_calculations()

    def set_empty_calculations(self):
        self.main_window_ui.suv.setText("")
        self.main_window_ui.sul.setText("")
        self.main_window_ui.mtv.setText("")
        self.main_window_ui.tlg.setText("")

    def calculate_and_show_info(self, seg):

        if not self.main_window_ui.weightInput.text() or not self.main_window_ui.heightInput.text() \
                or not self.main_window_ui.suvThreshold_2.text() or not self.main_window_ui.doseInput.text():
            msg = QMessageBox()
            msg.setIcon(QMessageBox.Warning)
            msg.setText("Unesi sve parametre!")
            msg.setWindowTitle("Greška")
            msg.exec_()
            return

        try:

            suv_max, suv_mean, active_slices = self.calculate_suv(seg)
            sul = self.calculate_sul(suv_mean)
            print("suv_max", suv_max)
            self.main_window_ui.suv.setText(f'{suv_mean:.5f}')
            self.main_window_ui.sul.setText(f'{sul:.5f}')

            mtv = self.calculate_mtv(seg, self.voxel_volume or 82.94, suv_max, active_slices)
            tlg = calculate_tlg(suv_mean, mtv)
            self.main_window_ui.mtv.setText(f'{mtv:.5f}')
            self.main_window_ui.tlg.setText(f'{tlg:.5f}')
        except Exception as e:
            print("An error occurred:", e)
            traceback.print_exc()

    def calculate_suv(self, seg):
        weight = float(self.main_window_ui.weightInput.text())
        dose = float(self.main_window_ui.doseInput.text().replace(',', '.'))
        return calculate_suv(self.ptFiles, seg, weight, dose, self.RescaleSlope, self.DoseCalibrationFactor, self.currentIndexPT)

    def calculate_mtv(self, seg, voxel_volume, suv_max, active_slices):
        weight = float(self.main_window_ui.weightInput.text())
        dose = float(self.main_window_ui.doseInput.text().replace(',', '.'))
        suv_threshold = (float(self.main_window_ui.suvThreshold_2.text()) / 100) * suv_max
        return calculate_mtv(self.ptFiles, seg, weight, dose, suv_threshold, voxel_volume, self.RescaleSlope, suv_max, active_slices)

    def calculate_sul(self, suv):
        is_woman = self.main_window_ui.genderW.isChecked()
        weight = int(self.main_window_ui.weightInput.text())
        height = int(self.main_window_ui.heightInput.text())
        return calculate_sul(suv, is_woman, weight, height)

    def another_slice(self):
        load_success = False
        _translate = QtCore.QCoreApplication.translate
        try:
            file_name = str(int(self.current_file_name) + 11)
            self.current_file_name = file_name
            file_path = self.base + "/" + self.current_file_name
            file_path = self.ptFiles[self.currentIndexPT + 1]
            self.currentIndexPT = self.currentIndexPT + 1
            data = pydicom.read_file(file_path)
            self.RescaleSlope = data.RescaleSlope
            #print("ehe", self.RescaleSlope)
            self.load_scan_info(data)
            data = data.pixel_array
            zoom = int(1008 / data.shape[1])
            new_data = ndi.zoom(data, zoom=zoom, order=1)
            new_data[new_data < 0] = 0
            new_data.astype(np.int16)
            self.pdw = new_data
            self.pixels = self.pdw
            load_success = True
        except Exception as ex:
            file_name = str(int(self.current_file_name) - 11)
            self.current_file_name = file_name
            traceback.print_exc()
        if load_success:
            self.slice_index += 1
            base, filename = os.path.split(file_path)
            self.base = base
            self.filename = filename
            extension = os.path.splitext(filename)[-1].lower()
            self.extension = extension
            self.main_window_ui.overlay_image.show_img(self.pdw)
            self.main_window_ui.overlay_image.draw()
            self.main_window_ui.menuMenu.actions()[0].setDisabled(True)
            self.man_algorithm()
            self.not_bold_text += 1
            self.display_info_on_overlay(self.get_info(), 1)
            self.load_first_imagect(self.currentIndexCT + 1)
            self.load_hybrid_image()


    def previous_slice(self):
        load_success = False
        _translate = QtCore.QCoreApplication.translate
        try:
            file_name = str(int(self.current_file_name) - 11)
            self.current_file_name = file_name
            file_path = self.base + "/" + self.current_file_name
            file_path = self.ptFiles[self.currentIndexPT - 1]
            self.currentIndexPT = self.currentIndexPT - 1
            data = pydicom.read_file(file_path)
            self.load_scan_info(data)
            data = data.pixel_array
            zoom = int(1008 / data.shape[1])
            new_data = ndi.zoom(data, zoom=zoom, order=1)
            new_data[new_data < 0] = 0
            new_data.astype(np.int16)
            self.pdw = new_data
            self.pixels = self.pdw
            load_success = True

        except Exception as ex:
            file_name = str(int(self.current_file_name) + 11)
            self.current_file_name = file_name
            traceback.print_exc()
        if load_success:
            self.slice_index -= 1
            base, filename = os.path.split(file_path)
            self.base = base
            self.filename = filename
            extension = os.path.splitext(filename)[-1].lower()
            self.extension = extension
            self.main_window_ui.overlay_image.show_img(self.pdw)
            self.main_window_ui.overlay_image.draw()
            self.main_window_ui.menuMenu.actions()[0].setDisabled(True)
            self.man_algorithm()
            self.not_bold_text += 1
            self.display_info_on_overlay(self.get_info(), 1)
            self.load_first_imagect(self.currentIndexCT - 1)
            self.load_hybrid_image()

    def clear_roi(self):
        if self.points:
            img = self.seg_man

            img[img == self.num_of_segments] = 0  # because the last segment has value equal to the number of segments
            self.seg_man = img
            self.num_of_segments -= 1  # decrease the number of segments on the current slice

            # creates the new segments pdw
            seg = self.seg_man

            obj = ndi.label(seg)[0]
            seg = np.where(obj > 0, obj, np.nan).astype(np.uint8)

            seg = sitk.GetImageFromArray(seg)
            pdw = self.pdw
            pdw_copy = (((np.copy(pdw)) / np.max(pdw)) * 255).astype(np.uint8)
            pdw_original = np.copy(pdw_copy).astype(np.uint8)
            pdw_original = sitk.GetImageFromArray(pdw_original)
            ovr = sitk.LabelOverlay(pdw_original, seg)
            ovr = sitk.GetArrayFromImage(ovr)
            self.segmented_pdws = np.copy(ovr)
            # updates the figures
            self.update_figures()
            self.main_window_ui.actionmanualROI.setDisabled(False)
            self.main_window_ui.actionmanualROI.setChecked(False)
            self.main_window_ui.actionclear.setDisabled(True)

    def clear_all(self):
        if self.num_of_segments == 0:
            return
        img = self.seg_man
        for i in range(1, self.num_of_segments + 1):
            img[img == i] = 0  # because the last segment has value equal to the number of segments
        self.seg_man = img
        self.num_of_segments = 0  # decrease the number of segments on the current slice

        # creates the new segments pdw
        seg = self.seg_man

        obj = ndi.label(seg)[0]
        seg = np.where(obj > 0, obj, np.nan).astype(np.uint8)

        seg = sitk.GetImageFromArray(seg)
        pdw = self.pdw
        pdw_copy = (((np.copy(pdw)) / np.max(pdw)) * 255).astype(np.uint8)
        pdw_original = np.copy(pdw_copy).astype(np.uint8)
        pdw_original = sitk.GetImageFromArray(pdw_original)
        ovr = sitk.LabelOverlay(pdw_original, seg)
        ovr = sitk.GetArrayFromImage(ovr)
        self.segmented_pdws = np.copy(ovr)

        # updates the figures
        self.update_figures()

    def toggle_manual(self):
        if self.main_window_ui.actionmanualROI.isChecked():
            self.main_window_ui.actionclear.setDisabled(False)
            self.main_window_ui.save_button.setDisabled(False)
            self.update_figures()
            self.points = [[], []]
            pdw_copy = (((np.copy(self.pdw)) / np.max(self.pdw)) * 255).astype(np.uint8)
            pdw_original = np.copy(pdw_copy).astype(np.uint8)
            self.segmented_pdws = pdw_original
            image = Image.new("P", (1008, 1008))
            self.seg_man = (np.array(image))

    def on_mouse_press(self, event):
        """ Detects the press of the mouse. This event is used as the beginning of the manual segmentation.
            From the moment the mouse button is pressed unit it is released, the coordinates are taken and used to generate the segment.
        """

        # ensures that the mode is manual, the segmentation hasn't already started and zoom or pan aren't being used
        if self.main_window_ui.actionmanualROI.isChecked() and self.select_dicom == False and self.main_window_ui.overlay_image.toolbar.mode == '':
            # selectRoi - variable used as an indication if the segmentation has started
            self.select_dicom = True
            # list of points from the mouse
            self.points = [[], []]

            self.num_of_segments += 1  # increases the number of segments for the current slice
            # takes the event coordinates
            self.points[0].append(event.xdata)
            self.points[1].append(event.ydata)
            # plots the starting point
            self.main_window_ui.overlay_image.axs_overlay_image.scatter(event.xdata, event.ydata, c='r')
            self.main_window_ui.overlay_image.axs_overlay_image.plot(event.xdata, event.ydata, ',', c='r')
            # updates the canvas
            self.main_window_ui.overlay_image.draw()

    def on_mouse_moved(self, event):
        """ Used for segmentation. Everytime the mouse is moved after it has been clicked, records the event coordinates
            and creates a line between the current point and the previous in order to make a closed shape.
        """
        # checks to see if the mode is manual and the segmentation has started
        if self.main_window_ui.actionmanualROI.isChecked() and self.select_dicom:
            # gets the event coordinated
            self.points[0].append(event.xdata)
            self.points[1].append(event.ydata)

            # draws the line for current point
            self.main_window_ui.overlay_image.axs_overlay_image.plot(self.points[0][-2:],
                                                                     self.points[1][-2:], c='r')
            # updates the canvas
            self.main_window_ui.overlay_image.draw()

    def on_mouse_release(self, event):
        """ Marks the end of segmentation. When the mouse is released the drawing of the current segment is finished.
            Ensures the shape is closed by connecting the first and the last point.
        """
        # checks if mode is manual and no tool is in use (pan/zoom)
        if self.main_window_ui.actionmanualROI.isChecked() and self.main_window_ui.overlay_image.toolbar.mode == '':
            self.select_dicom = False
            # draws the line between the first and the last point
            self.main_window_ui.overlay_image.axs_overlay_image.plot(
                [self.points[0][0], self.points[0][-1]],
                [self.points[1][0], self.points[1][-1]], c='r')
            # updates canvas
            self.main_window_ui.overlay_image.draw()

            # manual segmentation
            self.man_algorithm()
            self.main_window_ui.actionmanualROI.setDisabled(True)
            self.main_window_ui.actionmanualROI.setChecked(False)
            self.main_window_ui.actionclear.setDisabled(False)

    def man_algorithm(self):
        """ Creates the segmented pdw image based on the shape drawn. """
        # creates the tuple of coordinates required for the ImageDraw.Draw to draw a polygon
        if self.num_of_segments == 0:
            return

        pts = tuple(zip(self.points[0], self.points[1]))

        pom = Image.fromarray(self.seg_man)
        draw = ImageDraw.Draw(pom)
        # chooses the color to be the current number of segments on the slice for easier display
        f = int(self.num_of_segments)
        # draws the polygon
        draw.polygon(pts, fill=f)
        self.seg_man = np.array(pom)

        seg = self.seg_man
        # creates segmented pdw
        obj = ndi.label(seg)[0]
        seg = np.where(obj > 0, obj, np.nan).astype(np.uint8)

        seg = sitk.GetImageFromArray(seg)

        pdw = self.pdw
        pdw_copy = (((np.copy(pdw)) / np.max(pdw)) * 255).astype(np.uint8)
        pdw_original = np.copy(pdw_copy).astype(np.uint8)
        pdw_original = sitk.GetImageFromArray(pdw_original)
        ovr = sitk.LabelOverlay(pdw_original, seg)
        ovr = sitk.GetArrayFromImage(ovr)
        self.segmented_pdws = np.copy(ovr)
        self.update_figures()

   # str(self.patientName)
    #PatientName: {0} < br >
    def get_info(self):  # radiii
        if self.not_bold_text == 1:
            return (
                    f"" + "***" + "\n"
                                                  f"" + str(self.patientAge) + "\n"
                                                                               f"" + str(self.PatientBirthDate) + "\n\n"
                                                                                                                  f"" + str(
                self.modality) + "\n"
                                 f"" + str(self.studyDate) + "\n"
                                                             f"" + str(self.NumberOfSlices) + "\n"

            )

    def get_info_ct(self):  # radiii
        if self.not_bold_text == 1:
            return (
                    f"" + "***" + "\n"
                                                  f"" + str(self.patientAge) + "\n"
                                                                               f"" + str(self.PatientBirthDate) + "\n\n"
                                                                                                                  f"" + str(
                self.modality_ct) + "\n"
                                    f"" + str(self.studyDate) + "\n\n"
                                                                f"" + str(
                self.BodyPartExamined) + "\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n\n"  # moras da sredis indeks
                                         f"" + "DistanceSourceToDetecto " + str(self.DistanceSourceToDetector) + "\n"
                                                                                                                 f"" + "DistanceSourceToPatient " + str(
                self.DistanceSourceToPatient) + "\n"
                                                f"" + "Exposure " + str(self.Exposure) + "\n"
                                                                                         f"" + "ExposureTime " + str(
                self.ExposureTime) + "\n\n"
                                     f"" + "GeneratorPower " + str(self.GeneratorPower) + "\n"
                                                                                          f"" + "SoftwareVersions " + str(
                self.SoftwareVersions) + "\n"
                                         f"" + "XRayTubeCurrent " + str(self.XRayTubeCurrent) + "\n"

            )

    def get_info_h(self):  # radiii
        if self.not_bold_text == 1:
            return (
                    f"" + "***" + "\n"
                                                  f"" + str(self.patientAge) + "\n"
                                                                               f"" + str(self.PatientBirthDate) + "\n\n"
                                                                                                                  f"" + "HYBRID IMAGE (CT + PT)" + "\n"
                                                                                                                                                   f"" + str(
                self.studyDate) + "\n"
            )

    def show_info(self):
        msg = QtWidgets.QMessageBox()
        # msg.setIcon(QtWidgets.QMessageBox.Information)
        msg.setText("<u><b>INFORMATION FROM THE DICOM HEADER</u></b>")  # radi
        msg.setInformativeText(
            '''
<div style='text-align: left;'>  
        <div style='text-align: center;'>
            <span style='color:blue; font-size:9pt;'>-INFORMATION-</span>
        </div>           

Age: {1} <br>
Patient BirthDate: {2} <br>
Patient Sex: {3} <br>
Patient Weight: {4} <br>
Patient ID: {5} <br>
Patient Position: {6} <br>
Image Orientation Patient: {7} <br>
Image Position Patient: {8} <br>
Study Date: {9} <br>
Acquisition Date: {10} <br>
Acquisition Number: {11} <br>
Acquisition Time: {12} <br>
Study ID: {13} <br>
Study Time: {14} <br>
Institution Address: {15} <br>
Institution Name: {16} <br>
Institutional Department Name: {17} <br>
Manufacturer: {18} <br>
Manufacturer Model Name: {19} <br>
Device Serial Number: {20} <br>
Image Type: {21} <br>
Date Of Last Calibration: {22} <br>
Time Of Last Calibration: {23} <br>
        <div style='text-align: center;'>
            <span style='color:green; font-size:9pt;'>-PT INFORMATION-</span>
        </div>
Dose: {24} <br>
Actual Frame Duration: {25} <br>
Collimator Type: {26} <br>
Decay Correction: {27} <br>
Decay Factor: {28} <br>
Dose Calibration Factor: {29} <br>
Number Of Slices: {30} <br>
        <div style='text-align: center;'>
            <span style='color:green; font-size:9pt;'>-CT INFORMATION-</span>
        </div>
BodyPartExamined: {31} <br>
DistanceSourceToDetector: {32} <br>
DistanceSourceToPatient: {33} <br>
Exposure: {34} <br>
ExposureTime: {35} <br>
GeneratorPower: {36} <br>
SoftwareVersions: {37} <br>
XRayTubeCurrent: {38} <br></div>
'''.format(self.patientName, self.patientAge, self.PatientBirthDate, self.patientSex, self.PatientWeight,
           self.PatientID, self.PatientPosition, self.ImageOrientationPatient, self.ImagePositionPatient,
           self.studyDate, self.AcquisitionDate, self.AcquisitionNumber, self.AcquisitionTime, self.StudyID,
           self.StudyTime, self.InstitutionAddress, self.InstitutionName, self.InstitutionalDepartmentName,
           self.Manufacturer, self.ManufacturerModelName, self.DeviceSerialNumber, self.ImageType,
           self.DateOfLastCalibration, self.TimeOfLastCalibration, self.dose, self.ActualFrameDuration,
           self.CollimatorType, self.DecayCorrection, self.DecayFactor, self.DoseCalibrationFactor, self.NumberOfSlices,
           self.BodyPartExamined, self.DistanceSourceToDetector, self.DistanceSourceToPatient, self.Exposure,
           self.ExposureTime, self.GeneratorPower, self.SoftwareVersions,
           self.XRayTubeCurrent))
        msg.setWindowIcon(QtGui.QIcon("info.png"))
        msg.setWindowTitle(" ")
        msg.exec_()

    def display_info_on_overlay(self, info, i):  # radiii

        # You can modify this method to display the information on the overlay image
        # For example, you can use text annotations to display the information on the image.
        # Here's a basic example using Matplotlib's annotate function:
        if i == 1:
            if hasattr(self, 'text_overlay') and self.text_overlay is not None:
                try:
                    self.text_overlay.remove()
                except Exception as e:
                    print(f"Warning: Failed to remove text_overlay - {e}")
                self.text_overlay = None
            full_info = f"Current slice/slices: {self.slice_index}/{int(self.number_of_slice / 2)}\n"
            self.main_window_ui.overlay_image.fig_overlay.text(0.01, 0.99, info, fontsize=7, color='white', ha='left',
                                                               va='top',
                                                               bbox=dict(facecolor="black", alpha=0))
            self.text_overlay = self.main_window_ui.overlay_image.fig_overlay.text(0.01, 0.20, full_info, fontsize=7,
                                                                                   color='white', ha='left',
                                                                                   va='top',
                                                                                   bbox=dict(facecolor="black",
                                                                                             alpha=0))
            self.main_window_ui.overlay_image.draw()

        if i == 2:
            self.main_window_ui.overlay_image_2.fig_overlay.text(0.01, 0.99, info, fontsize=7, color='white', ha='left',
                                                                 va='top',
                                                                 bbox=dict(facecolor="black", alpha=0))
            self.main_window_ui.overlay_image_2.draw()

        if i == 3:
            self.main_window_ui.overlay_image_3.fig_overlay.text(0.01, 0.99, info, fontsize=7, color='white', ha='left',
                                                                 va='top',
                                                                 bbox=dict(facecolor="black", alpha=0))
            self.main_window_ui.overlay_image_3.draw()

    def save_excel(self):
        # Definisanje putanje do CSV fajla
        csv_path = 'data_kvapar.csv'

        # Provera da li CSV fajl već postoji
        file_exists = os.path.exists(csv_path)

        # Otvaranje CSV fajla u režimu dodavanja
        with open(csv_path, 'a', newline='') as csvfile:
            # Definisanje zaglavlja CSV fajla
            fieldnames = ['Patient', 'Age', 'Patient Birth Date', 'Study Date',
                          'Study Time', 'Dose', 'SUV', 'SUL', 'MTV', 'TLG']
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)

            # Ako fajl ne postoji, dodajemo zaglavlje
            if not file_exists:
                writer.writeheader()

            # Upisivanje novih podataka u CSV fajl
            writer.writerow({
                'Patient': self.patientName,  # Promenite ovo prema vašim potrebama
                'Age': self.patientAge,  # Promenite ovo prema vašim potrebama
                'Patient Birth Date': self.PatientBirthDate,  # Promenite ovo prema vašim potrebama
                'Study Date': self.studyDate,  # Promenite ovo prema vašim potrebama
                'Study Time': self.StudyTime,  # Promenite ovo prema vašim potrebama
                'Dose': self.dose,  # Promenite ovo prema vašim potrebama
                'SUV': self.main_window_ui.suv.text(),  # Promenite ovo prema vašim potrebama
                'SUL': self.main_window_ui.sul.text(),  # Promenite ovo prema vašim potrebama
                'MTV': self.main_window_ui.mtv.text(),  # Promenite ovo prema vašim potrebama
                'TLG': self.main_window_ui.tlg.text()  # Promenite ovo prema vašim potrebama
            })

    def exxit(self):
        QApplication.quit()

    def start_up(self):
        # get the display resolution
        # width
        try:

            # initialize the application
            app = QtWidgets.QApplication(sys.argv)
            main_window = MainWidget()
            main_window.dim = self

            icon = QtGui.QIcon()
            icon.addPixmap(QtGui.QPixmap("./resources/icon.png"), QtGui.QIcon.Normal, QtGui.QIcon.On)
            main_window.setWindowIcon(icon)
            self.after_processing(main_window)
            # info =self.get_info()  # Get information from show_info radi
            # self.display_info_on_overlay(self.get_info())  # Display information on overlay image radi

            # show the main window
            main_window.show()
            # plt.close(4)
            sys.exit(app.exec_())
        except Exception as e:
            traceback.print_exc()
            print(f"An error occurred: {e}")

    def test(self, x):
        a = self.sort[x]
        return a

    def get_next_file(self, directory, current_file, acquisitionTime):
        print(acquisitionTime)

        # Get list of files in the directory
        files = []
        self.sort = acquisitionTime
        with os.scandir(directory) as entries:
            # Collect file names and sort them
            files = sorted([entry.name for entry in entries if entry.is_file()], key=self.test)
        print(files)
        if current_file is None:
            return files[0]
        # Find index of current file
        try:
            current_index = files.index(current_file)
            next_index = current_index + 1
            if next_index < len(files):
                next_file = os.path.join(directory, files[next_index])
                return next_file
            else:
                print("No next file found.")
                return None
        except ValueError:
            print(f"File {current_file} not found in directory {directory}.")
            return None
