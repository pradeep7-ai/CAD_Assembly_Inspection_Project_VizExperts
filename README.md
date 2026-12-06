# CAD-Based Assembly Inspection - runnable prototype

## What this project does

This prototype reads the supplied CAD render, real assembly photo, labelled BMP mask and part-name JSON. It uses the stencil values in the mask to locate selected fasteners, then measures local grayscale texture and Canny edge density in the corresponding real-photo locations.

It creates:

- a CAD image with the supplied mask labels overlaid;
- a real-image screenshot with green / red / amber inspection markers;
- a side-by-side CAD vs real comparison;
- CSV and JSON inspection reports;
- a dashboard screenshot suitable for a project demonstration.

**Scope:** the current runnable sample automatically screens five fastener instances in `Dataset1` and four M8 bolt instances in `TestCase2`. It lists all 32 JSON parts, but the other parts are marked `NOT ASSESSED`; they are not guessed as present or absent. This is a transparent first prototype, not a trained all-parts production detector.

The detector uses simple image texture/edge features with thresholds tuned to the supplied photos and fixed camera views. It should be recalibrated for a new camera, distance, lighting, or assembly orientation. A production solution should use calibrated image registration, multi-view acquisition, and an instance-segmentation model trained on labelled real images.

## Folder structure

```text
CAD_Assembly_Inspection_Project/
  datasets/
    Dataset1/
      real_reference.webp
      cad_reference.webp
      component_mask.bmp
      part_map.json
      test_images/
        test_1_missing.webp
        test_2_altered.webp
        test_3_modified.webp
    TestCase2/
      real_reference.webp
      cad_reference.webp
      component_mask.bmp
      part_map.json
  src/inspector.py
  outputs/                  # generated when you run the code
  submission/               # compact PDF report
  run_inspection.py
  run_all_examples.bat
  run_testcase2.bat
  requirements.txt
```

## Run on Windows (VS Code / PyCharm)

1. Extract the ZIP file.
2. Open the extracted `CAD_Assembly_Inspection_Project` folder in VS Code or PyCharm.
3. Open Terminal in that folder.
4. Create and activate a virtual environment (recommended):

```bash
python -m venv .venv
.venv\\Scripts\\activate
```

5. Install dependencies:

```bash
python -m pip install -r requirements.txt
```

6. Run the TestCase2 example (the clearest missing-part sample):

```bash
python run_inspection.py --dataset TestCase2 --image reference
```

7. Run the Dataset1 reference and three test photos:

```bash
python run_inspection.py --dataset Dataset1 --image reference
python run_inspection.py --dataset Dataset1 --image test1
python run_inspection.py --dataset Dataset1 --image test2
python run_inspection.py --dataset Dataset1 --image test3
```

8. Run every example in one command:

```bash
python run_inspection.py --all
```

You can also double-click `run_all_examples.bat` on Windows. The script installs the dependencies and runs all examples.

## Where to find the generated results

For example, after running TestCase2, open:

```text
outputs/TestCase2/reference/06_dashboard_screenshot.png
```

The other outputs in that folder are:

- `01_cad_component_map.png`
- `02_real_inspection.png`
- `03_side_by_side.png`
- `04_inspection_report.json`
- `05_inspection_report.csv`
- `06_dashboard_screenshot.png`

## Expected demonstration output using the supplied examples

The fixed-view prototype is expected to screen the following positions:

- `TestCase2`: `Bolts_M8_1` and `Bolts_M8_2` are visually absent at the two upper holes; `Bolts_M8_3` and `Bolts_M8_4` are visible at the two lower positions.
- `Dataset1 / test1`: the top-right fastener at the labelled CAD position is visually absent; the other four labelled fasteners are visible.
- `Dataset1 / test2`: all five labelled fastener positions are visible.
- `Dataset1 / test3`: the top-left region has altered appearance and is marked for visual review by the low-confidence band where applicable.

These are results from screening selected fixed regions in the supplied photos; visually confirm the generated screenshots before submitting them.

## Understanding the mask and JSON

The JSON has a list of `Name` and `StencilValue` entries. The BMP mask stores the stencil value in its red channel. Code reads the red channel directly; do not convert the mask to grayscale. It resizes masks using nearest-neighbour interpolation when creating an overlay so that stencil IDs are not blended.

Some JSON components have no pixels in the supplied mask/view or are hidden from the camera. The prototype does not call those parts missing; it marks them as not assessed.

## Problem Statement 2 - high-level architecture

For checking position and dimensions, use this extended pipeline:

1. Export CAD part geometry, unique IDs, nominal dimensions and transforms from STEP/IGES/3D CAD.
2. Capture the physical assembly using a calibrated camera rig or depth camera / 3D scanner.
3. Detect and segment individual parts in the real image or point cloud.
4. Register the real scan to CAD coordinates (camera calibration, feature registration and ICP).
5. Match each detected component to its CAD instance.
6. Compare translation, rotation, diameter, thickness and surface/shape deviation against engineering tolerances.
7. Generate pass/fail/needs-review results with evidence images and measurement tables.

A single uncalibrated 2D photo is not enough to certify 3D dimensions. For precise dimensional inspection, obtain multiple calibrated views or a 3D scan.

## Troubleshooting

- If `python` is not found, install Python 3.10+ and ensure it is added to PATH.
- If `cv2` is missing, run `python -m pip install opencv-python`.
- Run commands from the extracted project root, not from the `src` directory.
- Do not rename the files within `datasets` unless you also update the paths in `src/inspector.py`.
- Keep the original mask BMP files unchanged.
