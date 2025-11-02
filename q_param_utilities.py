import statistics
import scipy.ndimage as ndi
import numpy as np
import pydicom


def calculate_suv_one_slice(pixels, seg, weight, dose, RescalSlope, DoseCF):
    obj = ndi.label(seg)[0]
    seg = np.where(obj > 0, obj, np.nan).astype(np.uint8)
    places = np.where(seg != 0)
    x_coord = places[0]
    y_coord = places[1]

    # Ako nema nijednog piksela u ROI, odmah vrati nule
    if len(x_coord) == 0:
        return 0, []

    all_suv_slice = []
    suv_max = 0

    for x, y in zip(x_coord, y_coord):
        activity = pixels[x, y] * RescalSlope
        suv = activity / (dose * 1e6 / (weight * 1000))
        all_suv_slice.append(suv)
        suv_max = max(suv, suv_max)

    return suv_max, all_suv_slice


def calculate_suv(files, reg_interest, weight, dose, RescalSlope, DoseCF, central_index):
    all_suv = []
    suv_max = 0
    suv_activity_threshold = 0.1  # prag ispod kojeg slajs neće biti uključen
    used_slice_count = 0
    active_slices = []

    def process_slice(i):
        pixels = get_pixels(files[i])
        suv_max_one_slice, all_suv_slice = calculate_suv_one_slice(
            pixels, reg_interest, weight, dose, RescalSlope, DoseCF
        )

        # Ako je slajs prazan, preskoči ga
        if not all_suv_slice:
            return False

        mean_suv = np.mean(all_suv_slice)
        median_suv = np.median(all_suv_slice)

        print(
            f"Slice {i}: mean SUV = {mean_suv:.3f}, median SUV = {median_suv:.3f}, max SUV = {suv_max_one_slice:.3f}"
        )

        if mean_suv < suv_activity_threshold:
            print(
                f"Slice {i} STOP jer je mean SUV ({mean_suv:.3f}) < prag ({suv_activity_threshold})"
            )
            return False  # prekini, slajs ispod praga
        nonlocal suv_max, used_slice_count
        suv_max = max(suv_max, suv_max_one_slice)

    # Ide unazad od centralnog slice-a
        all_suv.extend(all_suv_slice)
        used_slice_count += 1
        active_slices.append(i)
        return True  # nastavi
    for i in range(central_index, -1, -1):
        if not process_slice(i):
            break

    # Ide unapred od centralnog slice-a
    for i in range(central_index + 1, len(files)):
        if not process_slice(i):
            break

    print("Broj slajsova koji su ušli u SUV računanje:", used_slice_count)

    threshold = 0.4 * suv_max
    suv_above_threshold = [val for val in all_suv if val >= threshold]
    suv_mean = statistics.mean(suv_above_threshold) if suv_above_threshold else 0

    print("po slajsu suv means", suv_mean)
    return suv_max, suv_mean, active_slices

def get_pixels(pt_file):
    data = pydicom.dcmread(pt_file)
    data = data.pixel_array
    zoom = int(1008 / data.shape[1])
    new_data = ndi.zoom(data, zoom=zoom, order=1)
    new_data[new_data < 0] = 0
    new_data.astype(np.int16)
    pixels = new_data

    return pixels

def calculate_mtv(files, reg_interest, weight, dose, suv_threshold, voxel_volume, RescalSlope, suv_max, active_slices):
    """
    Računa MTV samo kroz listu indeksa active_slices koju je dao calculate_suv.
    Pretpostavka: voxel_volume je u mm^3, pa delimo sa 1000 da dobijemo cm^3.
    """
    threshold = suv_threshold
    mtv_voxels = 0

    for i in active_slices:
        pixels = get_pixels(files[i])
        # Ako je reg_interest 3D (shape: slices, h, w), izvući slice masku:
        if hasattr(reg_interest, "shape") and len(reg_interest.shape) == 3:
            mask_slice = reg_interest[i, :, :]
        else:
            # ako je reg_interest 2D (isti mask za sve slice-ove), koristimo je direktno
            mask_slice = reg_interest

        suv_max_slice, suv_slice_values = calculate_suv_one_slice(
            pixels, mask_slice, weight, dose, RescalSlope, DoseCF=1
        )

        if not suv_slice_values:
            continue

        # Broj voxela iznad praga na ovom slice-u
        mtv_voxels += sum(1 for val in suv_slice_values if val >= threshold)

    # Pretvaramo mm^3 -> cm^3
    mtv = (mtv_voxels * voxel_volume) / 1000.0

    print(f"Voxeli iznad praga: {mtv_voxels}, MTV: {mtv:.3f} cm³")
    print("voxel_volume (mm³):", voxel_volume)
    print("Active slices (SUV):", active_slices)
    print("Count SUV slices:", len(active_slices))
    print("Count SUV slices:", suv_threshold)
    return mtv


#def calculate_mtv(files, reg_interest, suv_threshold, weight, dose, voxel_volume, RescalSlope):
#    suv_over_threshold = 0
 #   for pt_file in files:
  #      pixels = get_pixels(pt_file)
   #     suv_over_threshold += calculate_mtv_one_slice(pixels, reg_interest, suv_threshold, weight, dose, RescalSlope)
    #return suv_over_threshold * voxel_volume


#def calculate_mtv_one_slice(pixels, reg_interest, suv_threshold, weight, dose, RescalSlope):
 #   obj = ndi.label(reg_interest)[0]
  #  reg_interest = np.where(obj > 0, obj, np.nan).astype(np.uint8)
   # places = np.where(reg_interest != 0)
    #x_coord = places[0]
    #y_coord = places[1]
    #suv_over_threshold = 0
    #for x, y in zip(x_coord, y_coord):
    #    activity = pixels[x, y] * RescalSlope
    #    suv = activity / (dose * 1e6 / (weight * 1000))
    #    if suv > suv_threshold:
    #        suv_over_threshold += 1
   # return suv_over_threshold


def calculate_tlg(suv, mtv):
    return suv * mtv


def calculate_sul(suv, is_woman, weight, height):
    value_one = 6.68
    value_two = 216
    if is_woman:
        value_one = 8.78
        value_two = 244
    bmi = (weight / ((height / 100) ** 2))
    lbm = (9.27 * 1000 * 1000 * weight) / (value_one * 1000 + value_two * bmi)
    sul = suv * (lbm / (weight * 1000))
    return sul
