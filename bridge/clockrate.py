"""Per-request timeline units. Audio uses absolute sample boundaries to avoid drift."""
from contextvars import ContextVar
_rate=ContextVar("fps",default=25)
_size=ContextVar("size",default=(1080,1920))
def configure(ticks,size=None):
 speed=254016000000/int(ticks)
 if not 1<=speed<=240:raise ValueError('时间基准无效')
 _rate.set(speed)
 if size:
  w,h=map(int,size.split('x'))
  if not (16<=w<=16384 and 16<=h<=16384):raise ValueError('序列尺寸无效')
  _size.set((w,h))
def fps():return _rate.get()
def dims():return _size.get()
def samples(a,b):return round(b*48000/fps())-round(a*48000/fps())
def rate():
 from fractions import Fraction
 return str(Fraction(fps()).limit_denominator(1001))
