# EPSG:25833 <-> Spielkoordinaten (x Ost, z Sued). Gemessen in 20_lagekontrolle.py
A,B,TX,TZ=0.9999682784463889,0.02204278332041695,-2.6497563554560637,-3.307249446115459
E0,N0=392256.516,5820287.539
def spiel(E,N):
    dx,dz=E-E0,N0-N
    return A*dx+B*dz+TX, -B*dx+A*dz+TZ
def utm(x,z):
    n=A*A+B*B; x=x-TX; z=z-TZ
    return (A*x-B*z)/n+E0, N0-(B*x+A*z)/n
if __name__=='__main__':
    print(spiel(*utm(100.,-50.)),spiel(392081.066,5820156.189))
