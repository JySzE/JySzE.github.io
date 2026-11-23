import os
import shutil
import subprocess


def clean_input(text):
    return text.strip().strip('"').strip("'").strip()


def actual_case(path):
    if not path:
        return path

    folder, name = os.path.split(path)

    try:
        for entry in os.listdir(folder):
            if entry.lower() == name.lower():
                return os.path.join(folder, entry)
    except OSError:
        pass

    return path


def resolve_tool(label, names, extra_dirs=()):
    for name in names:
        found = actual_case(shutil.which(name))
        if found:
            print(f"Found {label} in PATH: {found}")
            return found

    for directory in extra_dirs:
        for name in names:
            found = actual_case(shutil.which(name, path=directory))
            if found:
                print(f"Found {label} in {directory}: {found}")
                return found

    print(f"{label} was not found in PATH.")

    while True:
        entry = clean_input(
            input(f"Enter the path to {label} (the file, or the folder containing it; Q to quit): ")
        )

        if entry.lower() == "q":
            return None

        entry = os.path.expandvars(os.path.expanduser(entry))

        if os.path.isfile(entry):
            return actual_case(entry)

        if os.path.isdir(entry):
            for name in names:
                found = actual_case(shutil.which(name, path=entry))
                if found:
                    return found

        print(f"Could not find {label} at: {entry}")


def prompt_for_folder():
    while True:
        entry = clean_input(input("Enter the folder to scan (Q to quit): "))

        if entry.lower() == "q":
            return None

        entry = os.path.expandvars(os.path.expanduser(entry))

        if os.path.isdir(entry):
            return entry

        print(f"Folder not found: {entry}")


def scan_files_for_eia_608(input_folder, mpv_path, log_file):
    found_files = []

    print("\n========== SCANNING FOR EIA-608 ==========\n")

    with open(log_file, "w", encoding="utf-8") as log:
        for root, dirs, files in os.walk(input_folder):
            for filename in files:
                if not filename.lower().endswith(".mkv"):
                    continue

                file_path = os.path.join(root, filename)

                print(f"Scanning: {file_path}")

                command = [
                    mpv_path,
                    "--term-playing-msg=XXX",
                    "--vo=null",
                    "--ao=null",
                    "--frames=1",
                    "--quiet",
                    "--no-cache",
                    "--no-config",
                    file_path
                ]

                try:
                    result = subprocess.run(
                        command,
                        capture_output=True,
                        text=True,
                        encoding="utf-8",
                        errors="replace"
                    )

                    output = result.stdout + result.stderr

                    if "eia_608" in output.lower():
                        print(f"EIA-608 FOUND: {file_path}")
                        log.write(file_path + "\n")
                        log.flush()
                        found_files.append(file_path)

                except OSError as e:
                    print(f"SCAN ERROR: {file_path}: {e}")

    print(f"\nScan complete. Found {len(found_files)} file(s).")
    print(f"Log saved to: {log_file}")

    return found_files


def process_file(file_path, ffmpeg_path):
    backup_path = file_path + ".bak"
    temp_path = file_path + ".temp.mkv"

    if not os.path.isfile(file_path):
        print(f"SKIP: File not found: {file_path}")
        return

    if os.path.exists(backup_path):
        print(f"SKIP: Backup already exists: {backup_path}")
        return

    print(f"\nProcessing: {file_path}")

    command = [
        ffmpeg_path,
        "-hide_banner",
        "-y",
        "-i", file_path,
        "-map", "0",
        "-c", "copy",
        "-bsf:v", "filter_units=remove_types=6",
        "-map_metadata", "0",
        "-map_chapters", "0",
        temp_path
    ]

    try:
        result = subprocess.run(command)

        if result.returncode != 0 or not os.path.isfile(temp_path):
            print(f"FFMPEG ERROR: {file_path}")
            if os.path.exists(temp_path):
                os.remove(temp_path)
            return

        os.rename(file_path, backup_path)

        try:
            os.rename(temp_path, file_path)
            print(f"SUCCESS: {file_path}")
            print(f"Backup: {backup_path}")

        except OSError as e:
            print(f"REPLACEMENT ERROR: {e}")

            if os.path.exists(backup_path) and not os.path.exists(file_path):
                os.rename(backup_path, file_path)
                print("Original file restored.")

    except OSError as e:
        print(f"PROCESSING ERROR: {file_path}: {e}")

        if os.path.exists(temp_path):
            os.remove(temp_path)


def main():
    mpv_path = resolve_tool("mpv.com", ["mpv.com"], [r"C:\Program Files\MPV"])
    if not mpv_path:
        print("mpv.com is required. Exiting.")
        return

    ffmpeg_path = resolve_tool("FFmpeg", ["ffmpeg"])
    if not ffmpeg_path:
        print("FFmpeg is required. Exiting.")
        return

    input_folder = prompt_for_folder()
    if not input_folder:
        print("No folder selected. Exiting.")
        return

    log_file = os.path.join(input_folder, "eia_608_scan_log.txt")
    print(f"Log file will be saved to: {log_file}")

    found_files = scan_files_for_eia_608(input_folder, mpv_path, log_file)

    if not found_files:
        print("\nNo EIA-608 files found. Nothing to process.")
        return

    print(f"\n========== PROCESSING {len(found_files)} FILE(S) ==========")
    print("Original files will be backed up as .mkv.bak.")

    confirmation = input("\nProceed with FFmpeg processing? (Y/N): ").strip().lower()

    if confirmation != "y":
        print("Processing cancelled. Scan log has been saved.")
        return

    for file_path in found_files:
        process_file(file_path, ffmpeg_path)

    print("\n========== ALL DONE ==========")


if __name__ == "__main__":
    main()
