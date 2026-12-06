
from pathlib import Path
from astropy.io import fits

ROOT = Path(r"D:\Minor_project\data")

print("=" * 75)
print("HMI MAGNETIC FIELD FITS FILE INSPECTION")
print("=" * 75)

files = []

for pattern in ("*.fits", "*.fits.gz", "*.fts", "*.fts.gz"):
    files.extend(ROOT.rglob(pattern))

files = sorted(set(files))

print(f"\nTotal FITS files found: {len(files)}")

count = 0

for file in files:

    if "aia" in file.name.lower():
        continue

    try:
        with fits.open(file, memmap=False) as hdul:

            found = []

            for i, hdu in enumerate(hdul):

                header = hdu.header

                if hdu.data is None:
                    continue

                shape = getattr(hdu.data, "shape", None)

                content = str(header.get("CONTENT", "")).strip()
                btype = str(header.get("BTYPE", "")).strip()
                bunit = str(header.get("BUNIT", "")).strip()
                extname = str(header.get("EXTNAME", "")).strip()

                found.append({
                    "HDU": i,
                    "EXTNAME": extname,
                    "CONTENT": content,
                    "BTYPE": btype,
                    "BUNIT": bunit,
                    "SHAPE": shape
                })

            magnetic = [
                x for x in found
                if any(
                    term in (
                        x["EXTNAME"] + " " +
                        x["CONTENT"] + " " +
                        x["BTYPE"]
                    ).lower()
                    for term in ["br", "radial", "magnetic"]
                )
            ]

            if magnetic:

                count += 1

                print("\n" + "-" * 75)
                print("FILE:", file)

                for item in magnetic:
                    print(item)

    except Exception:
        continue

print("\n" + "=" * 75)
print("FILES WITH POSSIBLE MAGNETIC FIELD DATA:", count)
print("=" * 75)
