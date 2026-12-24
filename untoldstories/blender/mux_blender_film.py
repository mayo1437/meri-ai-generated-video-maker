"""Mux Blender PNG sequence + validated Hindi audio track -> final + preview. Usage:
python mux_blender_film.py fatehpur_sikri   (audio: deliverables/fatehpur-sikri-3d.mp4 track reused)
python mux_blender_film.py lal_bihari"""
import subprocess,sys,os
slug=sys.argv[1]; root=os.path.expanduser("~/workspace/darkhistory")
audio={"fatehpur_sikri":"fatehpur-sikri-3d.mp4","lal_bihari":"lal-bihari-3d.mp4"}[slug]
frames=f"{root}/blender/output/{slug}_frames/frame_%04d.png"
out=f"{root}/deliverables/{slug}-blender.mp4"; prev=f"{root}/deliverables/{slug}-blender-preview.mp4"
subprocess.run(["ffmpeg","-y","-framerate","24","-i",frames,"-i",f"{root}/deliverables/{audio}",
 "-map","0:v","-map","1:a","-c:v","libx264","-pix_fmt","yuv420p","-crf","18","-preset","medium",
 "-af","loudnorm=I=-14:TP=-1.5:LRA=11","-c:a","aac","-b:a","160k","-shortest",out],check=True)
subprocess.run(["ffmpeg","-y","-i",out,"-vf","scale=540:960","-c:v","libx264","-crf","28","-c:a","aac","-b:a","96k",prev],check=True)
print(out,prev)
