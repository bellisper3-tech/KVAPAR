import os
import pydicom
import shutil
from tkinter import Tk, filedialog


def select_folder():
    root = Tk()
    root.withdraw()  # Sakrijemo glavni prozor
    folder_path = filedialog.askdirectory(title="Izaberite glavni folder koji želite da sortirate")
    root.destroy()  # Zatvorimo Tkinter prozor
    return folder_path


def sort_dicom_files(source_folder):
    # Kreiranje CT i PT foldera
    modalities = {'CT': os.path.join(source_folder, 'CT'), 'PT': os.path.join(source_folder, 'PT')}

    for modality_folder in modalities.values():
        os.makedirs(modality_folder, exist_ok=True)

    # Kreiranje dodatnih foldera unutar PT foldera
    pt_corrected_folder = os.path.join(modalities['PT'], 'PT Corrected')
    pt_not_corrected_folder = os.path.join(modalities['PT'], 'PT Not Corrected')
    os.makedirs(pt_corrected_folder, exist_ok=True)
    os.makedirs(pt_not_corrected_folder, exist_ok=True)

    modalities_found = {'CT': 0, 'PT': 0, 'PT Corrected': 0, 'PT Not Corrected': 0}

    for root, dirs, files in os.walk(source_folder):
        for file in files:
            file_path = os.path.join(root, file)
            try:
                dicom_data = pydicom.dcmread(file_path)
                modality = dicom_data.Modality
                if modality == 'CT':
                    output_folder = modalities['CT']
                    shutil.move(file_path, output_folder)
                    print(f"File '{file}' successfully moved to '{output_folder}' as modality '{modality}'.")
                    modalities_found[modality] += 1
                elif modality == 'PT':
                    # Proveravamo da li je PET Uncorrected ili Corrected
                    if hasattr(dicom_data, 'SeriesDescription') and 'Uncorrected' in dicom_data.SeriesDescription:
                        output_folder = pt_not_corrected_folder
                        modalities_found['PT Not Corrected'] += 1
                    else:
                        output_folder = pt_corrected_folder
                        modalities_found['PT Corrected'] += 1

                    shutil.move(file_path, output_folder)
                    print(f"File '{file}' successfully moved to '{output_folder}' as modality '{modality}'.")
                    modalities_found[modality] += 1
            except Exception as e:
                print(f"Error while processing file '{file}': {str(e)}")

    print("Total modalities found:")
    for modality, count in modalities_found.items():
        print(f"{modality}: {count} file(s)")