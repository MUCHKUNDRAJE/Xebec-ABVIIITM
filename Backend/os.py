import os

def list_all_files(root_dir):
    files = []
    for dirpath, _, filenames in os.walk(root_dir):
        for name in filenames:
            files.append(os.path.join(dirpath, name))
    return files

# Example
if __name__ == "__main__":
    directory = directory = r"C:\Users\phiwa\Desktop\demo-cluster-god\Xebec-ABVIIITM\Backend"

    all_files = list_all_files(directory)
    for f in all_files:
        print(f)
