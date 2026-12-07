
import cv2
import numpy as np
import tifffile

from config import DATASET_PATH


def main():

    checked = 0
    same_order = 0
    reversed_order = 0
    ambiguous = 0
    other = 0

    image_paths = sorted(
        path
        for path in DATASET_PATH.rglob("*.tif")
        if not path.name.endswith("_mask.tif")
    )

    for image_path in image_paths[:100]:

        image_cv2 = cv2.imread(
            str(image_path),
            cv2.IMREAD_UNCHANGED
        )

        image_tiff = tifffile.imread(image_path)

        if image_cv2 is None:
            raise RuntimeError(f"Unreadable: {image_path}")

        same = np.array_equal(
            image_cv2,
            image_tiff
        )

        reversed_channels = np.array_equal(
            image_cv2,
            image_tiff[:, :, ::-1]
        )

        checked += 1

        if same and reversed_channels:
            ambiguous += 1

        elif same:
            same_order += 1

        elif reversed_channels:
            reversed_order += 1

        else:
            other += 1

    print("Checked images:", checked)
    print("Same channel order:", same_order)
    print("Reversed channel order:", reversed_order)
    print("Ambiguous channel order:", ambiguous)
    print("Other differences:", other)


if __name__ == "__main__":
    main()
