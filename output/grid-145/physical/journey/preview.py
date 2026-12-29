from pathlib import Path
from PIL import Image
out=Path(__file__).resolve().parent
sheet=Image.open(out/'poses.png')
frames=[]
for i in range(3):
    frame=Image.new('RGB',(724,524),'white')
    for k in range(4):
        frame.paste(sheet.crop((362*i,262*k,362*(i+1),262*(k+1))),(362*(k%2),262*(k//2)))
    frames.append(frame)
frames[0].save(out/'journey.gif',save_all=True,append_images=frames[1:],duration=480,loop=0)
