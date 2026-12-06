from __future__ import annotations
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
from inspector import DATASET_CONFIG, OUTPUT_ROOT, inspect_image, run_all  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the CAD assembly inspection prototype")
    parser.add_argument("--dataset", choices=["Dataset1", "TestCase2", "all"], default="TestCase2")
    parser.add_argument("--image", default="reference", help="Dataset1: reference, test1, test2, test3. TestCase2: reference")
    parser.add_argument("--output", default=str(OUTPUT_ROOT), help="Output folder")
    parser.add_argument("--all", action="store_true", help="Run every supplied example image")
    args = parser.parse_args()
    output = Path(args.output).resolve()
    if args.all or args.dataset == "all":
        results = run_all(output)
        print(f"Completed {len(results)} example inspections.")
        for result in results:
            print(f"{result['dataset']}/{result['image']}: present={result['present']}, not_detected={result['not_detected']}, review={result['present_review']}, not_assessed={result['not_assessed']}")
        print(f"Outputs: {output}")
        return
    if args.image not in DATASET_CONFIG[args.dataset]["images"]:
        parser.error(f"Invalid image '{args.image}' for {args.dataset}. Choices: {list(DATASET_CONFIG[args.dataset]['images'])}")
    result = inspect_image(args.dataset, args.image, output)
    print("\nINSPECTION SUMMARY")
    print(f"Dataset: {result['dataset']} | Image: {result['image']}")
    print(f"JSON parts: {result['total_parts_in_json']}")
    print(f"Screened fasteners: {result['automatically_screened_instances']}")
    print(f"Present: {result['present']} | Not detected: {result['not_detected']} | Review: {result['present_review']}")
    print(f"Not assessed: {result['not_assessed']}")
    print(f"Results saved to: {output / args.dataset / args.image}")
    print("Open 06_dashboard_screenshot.png to view the output.")


if __name__ == "__main__":
    main()
