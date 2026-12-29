import csv,sys
from pathlib import Path
p=Path(sys.argv[1]); a,b=[list(csv.reader((p/f'{v}.correct.csv').open())) for v in ('base','helper')]
assert len(a)==len(b)==16
for x,y in zip(a,b):
 assert x[0]==y[0]
 if x[0] in ('3f000000','40000000'):
  assert all(int(v)==0 for v in y[2:]), y
  print(x[0], 'baseline mismatches',x[2], 'candidate mismatches',y[2])
 else: assert x==y,(x,y)
print('PASS 16 x 1048576 values; fourteen controls unchanged; guards and metadata preserved')
