"""Build with Python 3, JDK 17, Android SDK platform 35, Build Tools 35."""
import hashlib, os, secrets, subprocess, sys, zipfile
from pathlib import Path as P
from xml.etree import ElementTree as ET
os.chdir(P(__file__).resolve().parent)
bt=P(sys.argv[1]).resolve()
sdk=P(sys.argv[2]).resolve()
work=P(sys.argv[3]).resolve()
out=P(sys.argv[4]).resolve()
work.mkdir(parents=True,exist_ok=True)
out.parent.mkdir(parents=True,exist_ok=True)
stage=work/('build-'+secrets.token_hex(4))
stage.mkdir()
gen=stage/'gen';gen.mkdir()
classes=stage/'classes';classes.mkdir()
dex=stage/'dex';dex.mkdir()
def run(*cmd):
    subprocess.run([str(c) for c in cmd],check=True)
def tool(name):
    return bt/(name+('.exe' if os.name=='nt' else ''))
net=P('assets/t1-256x10-distilled-swa-2432500.pb.gz')
native=P('lib/arm64-v8a/liblc0.so')
def sha(data):return hashlib.sha256(data).hexdigest()
assert sha(net.read_bytes())=='bc27a6cae8ad36f2b9a80a6ad9dabb0d6fda25b1e7f481a79bc359e14f563406'
assert sha(native.read_bytes())=='1a29b2c368190e9aa8c6776c2dc393165f975205b09819f5531a0409b01fe03f'
assert not ET.parse('AndroidManifest.xml').findall('uses-permission')
run(tool('aapt2'),'compile','--dir','res','-o',stage/'res.zip')
raw=stage/'raw.apk'
run(tool('aapt2'),'link','-I',sdk,'--manifest','AndroidManifest.xml','--java',gen,'-A','assets','-0','gz','-o',raw,stage/'res.zip')
run('javac','-encoding','UTF-8','-source','8','-target','8','-bootclasspath',str(sdk)+os.pathsep+str(bt/'core-lambda-stubs.jar'),'-d',classes,*P('src').glob('*.java'),*gen.rglob('*.java'))
run('jar','cf',stage/'code.jar','-C',classes,'.')
run('java','-cp',bt/'lib/d8.jar','com.android.tools.r8.D8','--release','--min-api','24','--lib',sdk,'--output',dex,stage/'code.jar')
with zipfile.ZipFile(raw,'a',compression=zipfile.ZIP_DEFLATED) as z:
    z.write(dex/'classes.dex','classes.dex')
    z.write(native,native.as_posix())
aligned=stage/'aligned.apk'
run(tool('zipalign'),'-f','4',raw,aligned)
key=work/'lite.p12';pw=work/'signing.secret'
if not key.exists():
    pw.write_text(secrets.token_hex(24),encoding='ascii')
    run('keytool','-genkeypair','-storetype','PKCS12','-keystore',key,'-storepass:file',pw,'-alias','lite','-keyalg','RSA','-keysize','3072','-validity','10950','-dname','CN=Chessformer Lite Local Build')
sign=['java','-jar',bt/'lib/apksigner.jar']
run(*sign,'sign','--ks',key,'--ks-pass','file:'+str(pw),'--v4-signing-enabled','false','--out',out,aligned)
run(*sign,'verify','--verbose','--print-certs',out)
run(tool('zipalign'),'-c','4',out)
run(tool('aapt'),'dump','badging',out)
with zipfile.ZipFile(out) as z:
    assert z.testzip() is None
    for f in [net,native]:assert z.read(f.as_posix())==f.read_bytes()
    assert len(z.read('classes.dex'))>10000
print('APK',out,out.stat().st_size,sha(out.read_bytes()))
