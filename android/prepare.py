"""Extract the verified LC0 ELF. Remove only the embedded default network trailer."""
import hashlib, struct, zipfile, sys, pathlib, shutil
p=pathlib.Path
apk=p(sys.argv[1])
assert hashlib.sha256(apk.read_bytes()).hexdigest()=='1ceb6ac5dd454fd41417debebc1ecd40172f0a83d451b67a9fd1fa1e30470a34'
target=p("lib/arm64-v8a/liblc0.so")
data=zipfile.ZipFile(apk).read(target.as_posix())
end=len(data)-8-int.from_bytes(data[-8:-4],"little")
assert data[-4:]==b'Lc0!' and data[end:end+2]==b'\x1f\x8b'
assert data[:5]==b"\x7fELF\x02" and struct.unpack_from("<H",data,18)[0]==183
assert end==struct.unpack_from("<Q",data,40)[0]+struct.unpack_from("<H",data,60)[0]*64
target.parent.mkdir(parents=True,exist_ok=True)
target.write_bytes(data[:end])
net=p(sys.argv[2])
assert hashlib.sha256(net.read_bytes()).hexdigest()=="bc27a6cae8ad36f2b9a80a6ad9dabb0d6fda25b1e7f481a79bc359e14f563406"
p('assets').mkdir(exist_ok=True)
dest=p("assets/t1-256x10-distilled-swa-2432500.pb.gz")
if net.resolve()!=dest.resolve():shutil.copyfile(net,dest)
print("Engine",hashlib.sha256(target.read_bytes()).hexdigest())
