import os, shutil

# Astral Age — The Hollow Moon: hand in the sheet of the video's stills.
# The video itself (video.mp4) was built by make_video.py; this program
# only copies its keyframes sheet to the output the sandbox grades.
# keyframes.jpg is a JPEG, but the gate takes it as a PNG or a JPEG, so
# copying it unchanged to entry.png is what the kit's example does.
out = os.path.join(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"), "entry.png")
shutil.copyfile(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "keyframes.jpg"), out)
print(out)
