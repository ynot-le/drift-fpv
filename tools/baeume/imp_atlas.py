# Setzt die Einzelbilder zum Atlas zusammen (Blender liest EXR), Farbe unter Alpha aufgefuellt
import bpy, numpy as np, os
B=os.path.expanduser('~/drift-berlin/baum'); r={}
for n in 'fn':
    for i in range(48):
        im=bpy.data.images.load(f'{B}/imp/{n}_{i}.exr'); a=np.empty(256*256*4,np.float32); im.pixels.foreach_get(a); r[f'{n}{i}']=a.reshape(256,256,4)[::-1]; bpy.data.images.remove(im)
np.savez(B+'/imp.npz',**r)
