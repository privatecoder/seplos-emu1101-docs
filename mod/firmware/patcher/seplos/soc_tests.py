"""Synthetic tests of real Thumb in the pinned application. No device I/O."""
from .machine import Machine,PowerLoss,ascii_frame,frame
from .marker_uart0_tests import uart0_exchange
from .selftest import ascii_payload
from unicorn.arm_const import UC_ARM_REG_SP

def required(version):
    common=('soc-snapshot-and-isolation','soc-address-and-wire')
    return common if version=='1.5.7' else common+(
        'soc-setting-validation','soc-persistence-and-interruption',
        'soc-monitor-native-parity','soc-current-and-validity','soc-wait-and-release',
        'soc-threshold-boundaries','soc-priority-and-recovery','soc-bank-records')

HI=0x20000cc8
LO,V,SOC,ROUND=HI+2,HI+10,HI+16,HI+86
Q,F,EV,STATUS=0x200015ec,0x200000f5,0x20000035,0x200000ac
P=0x20001300
N,P80,G5=0x200013f5,0x20001404,0x2000002d
GATE,LOW,HIGH=0x20001602,0x20001604,0x20001608
UNIT=28*3600

def put(m,a,v,n=1):
    m.put(a,int(v).to_bytes(n,'little',signed=v<0))

def query(m,data,port=1,address=0,raw=None):
    packet=raw or ascii_frame(address,0x64,data)
    result=m.transact(packet,True) if port else uart0_exchange(m,packet)
    return ascii_payload(result,address) if result else None

def limits(m):
    for i,v in [(0,3500),(1,3400),(2,3000),(3,3100),(4,3650),(10,5600),
                (14,5760),(50,12000),(52,-12000),(58,28000),(59,7500)]:
        put(m,P+2*i,v,2)
    for i,v in [(5,16),(18,15),(19,5),(20,96),(21,80)]:
        put(m,0x200013f0+i,v)

def cycle(m):
    sp=m.uc.reg_read(UC_ARM_REG_SP)
    m.execute(0x619c,0x61b0)
    assert m.uc.reg_read(UC_ARM_REG_SP)==sp
    return (m.num(Q,4)//UNIT,bool(m.num(F)&2),bool(m.num(EV)&2))

def setup(image,facts,mode=2,soc=990,voltage=5680,p80=96,spread=0,code=55):
    m=Machine(image,facts)
    m.put(0x20000028, bytes.fromhex('3fdfff3fbf9fbf9f'))
    limits(m)
    put(m,P80,p80)
    for a,v in [(HI,(voltage*10+15)//16),(LO,voltage*10//16),(V,voltage),
                (SOC-4,soc*28),(SOC-2,28000),(SOC,soc),(SOC+68,soc),
                (ROUND,(soc+5)//10),(GATE,31),(LOW,30),(HIGH,1800)]:
        put(m,a,v,2)
    put(m,Q-12,1000*UNIT,4)
    put(m,Q,soc*UNIT,4)
    put(m,STATUS,16)
    if facts['soc']['policy']:
        put(m,image.sp+1,0xa6)
        cache=image.sp+4
        if mode:
            m.put(cache,bytes((216,mode,code,spread)))
            # Prime comparison key using a real nonqualifying pass.
            put(m,GATE,0,2)
            m.execute(0x61a4,0x61a8)
            put(m,GATE,31,2)
            put(m,cache+4,1800,2)
            put(m,cache+6,30,2)
    return m

def validate_soc(original,patched,facts,build):
    full=build['patch_version']=='1.6.8'
    assert build['soc']['policy']==full
    cache=patched.sp+4
    def board(a=0):
        m=Machine(patched,facts)
        m.defaults(a)
        return m
    def new(*args,**kwargs):
        return setup(patched,facts,*args,**kwargs)
    def snapshot():
        m=new(0,989)
        put(m,HI+8,-100,2)
        put(m,HI+72,5600,2)
        for port in (0,1):
            rtn,data=query(m,b'\x09',port)
            assert rtn==0 and len(data)==32 and data[:6]==bytes([1,16,0,0,0,0]),data
            assert data[6:18]==bytes.fromhex('03dd ff9c 1630 0dde 0dde 15e0')
            assert data[18:]==bytes([99,31,0,30,7,8])+bytes(8)
        assert not m.nv_ops and not m.saves
        if not full:
            assert original.app[0x619c:0x61b0]==patched.app[0x619c:0x61b0]
            assert original.app[0x8c08:0x92bc]==patched.app[0x8c08:0x92bc]
    def wire():
        for port in (0,1):
            m=board(1)
            assert query(m,b'\x09',port,1)[0]==0
            assert query(m,b'\x09\0',port,1)==(5,b'')
            assert query(m,b'\x09',port,2) is None
            if not full:
                for q in (b'\x0a',b'\x0b\0\0\0'):
                    assert query(m,q,port,1) in (None,(5,b''))
                    assert not m.nv_ops
                continue
            limits(m)
            write=bytes((11,2,55,30))
            assert query(m,write,port,2) is None
            req=ascii_frame(1,0x64,write)
            for raw in (req[:-3]+b'ZZ\r',req[:-2]+b'\r',req.replace(b'0B',b'0b')):
                assert query(m,write,port,1,raw) in (None,(5,b''),(2,b''),(3,b''))
            for at,char in ((9,ord('7')),(14,ord('b')),(15,ord('G')),(12,ord('6'))):
                body=bytearray(req[1:-5])
                body[at-1]=char
                raw=b'~'+body+f'{(-sum(body))&65535:04X}'.encode()+b'\r'
                result=query(m,write,port,1,raw)
                assert result is None or result[0]!=0,(at,port,result)
            assert not m.nv_ops
            put(m,0x20000028,m.num(0x20000028)&254)
            assert query(m,write,port,1)==((4,b'') if port else (0,b'\1\2\x37\x1e\2'))
            put(m,0x20000028,m.num(0x20000028)|1)
            assert query(m,write,port,1)==(0,b'\1\2\x37\x1e\2')
            assert query(m,b'\x0a',port,1)==(0,b'\1\2\x37\x1e\2')
    def settings():
        m=board()
        limits(m)
        assert query(m,b'\x0a')==(0,bytes([1,0,0,0,0]))
        for vals in ((),(0,55,0),(1,50,0),(2,60,0),(3,55,0),(1,55,101),
                     (1,55),(2,55,0,0),(255,255,255)):
            reply=query(m,bytes((11,*vals)))
            assert reply in (None,(5,b'')),(vals,reply)
        assert not m.nv_ops
        for code in range(51,60):
            assert query(m,bytes([11,1,code,100]))==(0,bytes([1,1,code,100,1]))
        for a,bad,width in ((P+8,3550,2),(P+4,3550,2),(P+6,3550,2),
                            (P+28,5680,2),(P+28,5684,2),(P+28,65531,2),(P+28,65535,2),(N,6,1),(N,17,1),
                            (P80,69,1),(P80,100,1)):
            limits(m)
            assert query(m,bytes([11,2,55,30]))[0]==0
            put(m,a,bad,width)
            assert query(m,bytes([10]))==(0,bytes([1,2,55,30,3]))
            assert query(m,bytes([11,2,55,30]))==(5,b'')
            q=new(soc=989)
            put(q,a,bad,width)
            put(q,HI+8,-100,2)
            result=cycle(q)
            assert result[0]!=1000 and not result[2] and q.num(cache+11)==3,(a,bad,result)
        assert query(m,bytes( [11,0,0,0]))==(0,bytes([1,0,0,0,0]))
        m=new()
        put(m,P+28,5750,2)
        assert not cycle(m)[2] and m.num(cache+4,2)==1
        assert query(m,bytes([8,10]))[0]==0 and m.num(cache+4,2)==1
        assert query(m,bytes([11,1,55,0]))[0]==0 and m.num(cache+4,4)==0
    def persistence():
        d=facts['cutoff']
        start=d['nv_primary']
        def reboot(m):
            n=Machine(patched,facts)
            n.put(start,m.read(start,8192))
            n.defaults(1)
            assert n.num(cache+4,4)==0 and n.num(cache+8,4)==0
            return n
        def configured():
            m=board(1)
            limits(m)
            assert query(m,bytes([11,1,55,30]),1,1)==(0,bytes([1,1,55,30,1]))
            return m
        m=configured()
        assert query(m,bytes([8,10]),1,1)[0]==0
        assert m.transact(frame(1,0xa1,m.payload()),True)==frame(1,0xa1)
        put(m,0x20000028,m.num(0x20000028)|0x18)
        for action in (31,16):
            assert query(m,b'\x0a',1,1)[1][1]==1
            assert ascii_payload(m.transact(ascii_frame(1,0x45,bytes([0,4,action])),True),1)==(0,b'')
            n=reboot(m)
            assert n.read(cache,4)==bytes([216,1,55,30]) and n.num(cache-1)==10
            assert n.num(cache-4)==int(action==31)
        pages=m.read(start,8192)
        for page in (start,d['nv_backup']):
            for length in range(176,184):
                m.put(start,pages)
                m.put(page+length,b'\xff'*(184-length))
                assert reboot(m).num(cache,4)==0
            for i in (0,172,175,176,179,180,183):
                m.put(start,pages)
                put(m,page+i,m.num(page+i)^1)
                assert reboot(m).num(cache,4)==0
        for fail in range(1,5):
            m=configured()
            m.nv_step=0
            m.nv_fail_at={fail}
            assert query(m,bytes([11,2,55,30]),1,1)==(8,b'')
            assert m.num(cache+1)==1 and reboot(m).num(cache,4)==0
            m=configured()
            m.nv_step=0
            m.nv_cut_after=fail
            try:
                query(m,bytes([11,2,55,30]),1,1)
            except PowerLoss:
                pass
            else:
                raise AssertionError('missing power cut')
            assert reboot(m).num(cache+1)==(2 if fail==4 else 0)
    def parity():
        for soc in (940,989,990,999,1000):
            for voltage in (5600,5680):
                boards=[new(mode,soc,voltage) for mode in (0,1)]
                oem=setup(original,facts,0,soc,voltage)
                for i in range(3):
                    expected=cycle(oem)
                    for m in boards:
                        assert cycle(m)==expected
                        for a,n in ((Q,4),(F,1),(EV,1),(GATE,8),(SOC,2)):
                            assert m.read(a,n)==oem.read(a,n)
                if soc>=990 and voltage==5680:
                    assert boards[1].num(cache+9)==2 and not boards[1].num(cache+8)
    def validity():
        for status in (1,16,130):
            for current in (-100,-1,0,83,279,280,299,300,400,1000):
                m=new()
                put(m,STATUS,status)
                put(m,HI+8,current,2)
                ok=status==16 and 0<=current<300
                assert cycle(m)==(990,False,ok),(status,current)
                if status==130:
                    assert m.num(LOW,2)==0
                    assert m.num(cache+6,2)==(31 if 0<=current<280 else 0)
        for a,v,n in ((0x20000005,16,1),(EV-5,1,1),(EV-5,2,1),(EV-5,4,1),
                      (EV-2,1,1),(HI,4301,2),(LO,1999,2),(LO,3349,2),
                      (LO,3551,2),(V,5700,2),(GATE,29,2),(P+4,3550,2)):
            m=new()
            put(m,a,v,n)
            assert not cycle(m)[2] and not m.num(cache+4,4),(a,v)
        for soc in (989,990):
            for addr,mask in ((EV-3,2),(EV-3,8),(0x200000bb,8),(EV-2,16),
                              (EV-2,128),(EV-1,2),(EV-1,32),(EV,1),(EV,64)):
                m=new(soc=soc)
                put(m,addr,mask)
                assert cycle(m)==(soc,False,False) and m.num(cache+4,4)==0,(soc,addr,mask)
        m=new()
        put(m,HI+8,1000,2)
        assert not cycle(m)[2] and m.num(cache+6,2)==0
        put(m,HI+8,83,2)
        for i in range(31):
            assert cycle(m)[2]==(i==30)
        m=new()
        put(m,HI+8,-1,2)
        assert not cycle(m)[2] and m.num(cache+4,4)==0
        put(m,HI+8,0,2)
        for i in range(1801):
            assert cycle(m)[2]==(i==1800),i
    def wait():
        for p80 in (70,94,95,96,98,99):
            for soc in (940,989,990,995,999,1000):
                m=new(2,soc,p80=p80)
                rows=[cycle(m) for _ in range(3)]
                assert rows[0][0]==(980 if soc==940 else 1000 if soc==989 else soc)
                assert rows[-1][0]==(1000 if soc<990 else soc)
                assert rows[-1][2]==(soc!=990 or p80<99),(p80,soc,rows)
                if soc>=990:
                    assert not any(row[1] for row in rows)
            m=new(2,1000,p80=p80)
            assert cycle(m)[2]
            for tail in (5,4):
                put(m,Q,(10*p80+tail)*UNIT,4)
                assert cycle(m)[2]==(tail==5)
            assert m.num(cache+4,2)==0
            put(m,Q,1000*UNIT,4)
            assert not cycle(m)[2]
        for soc in (989,990):
            m=new(2,soc)
            assert cycle(m)[2]
            for i in range(2):
                put(m,Q,989*UNIT,4)
                assert cycle(m)[0]==989
            put(m,G5,m.num(G5)&253)
            assert not cycle(m)[2]
            put(m,G5,m.num(G5)|2)
            assert not cycle(m)[2]
        m=new()
        assert cycle(m)[2]
        put(m,HI,3100,2)
        assert not cycle(m)[2]
    def voltage():
        for code in range(51,60):
            for offset in (-1,0,1):
                m=new(voltage=(300+code)*16+offset,code=code)
                assert cycle(m)[2]==(offset>=0),(code,offset)
        for spread in (0,30,31,218):
            m=new(spread=30)
            put(m,HI,3568 if spread==218 else 3550+(spread+1)//2,2)
            put(m,LO,m.num(HI,2)-spread,2)
            assert cycle(m)[2]==(spread<=30)
        m=new(2,940,5600)
        assert cycle(m)==(980,False,False)
        assert cycle(m)==(980,False,False)
        for n in (7,8,15,16):
            m=new()
            put(m,N,n)
            put(m,V,n*355,2)
            put(m,cache+20,n)
            assert cycle(m)[2]
    def priority():
        for hard in (False,True):
            m=new()
            put(m,0x20000028,0x7f if hard else 0x3f)
            assert cycle(m)==(990,False,True)
            m.execute(0x61b0,0x61b4)
            assert bool(m.num(0x200000b5)&2)==(not hard)
            put(m,HI+8,-1100,2)
            m.run(0x870c)
            for i in range(10):
                m.execute(0x61b0,0x61b4)
            assert m.num(0x200000b5)&2
            m=new()
            put(m,0x20000028,0x7f if hard else 0x3f)
            assert cycle(m)[2]
            put(m,EV-4,0x22)
            put(m,STATUS,2)
            assert cycle(m)[0]==1000
            m.execute(0x61b0,0x61b4)
            assert not m.num(0x200000b5)&2
    def bank():
        for warned,waiting,target in ((0,0,3300),(1,0,2200),(3,0,100),(0,1,2200),
                                      (0,2,1100),(0,3,0)):
            m=new()
            ag=0x2000164c
            put(m,0x20000026,2)
            put(m,0x20000518,7,4)
            put(m,0x20001634,3550,2)
            put(m,ag,3)
            put(m,ag+1,3)
            put(m,ag+32,99,2)
            put(m,ag+36,3300,2)
            put(m,cache-1,10)
            for i in range(3):
                row=0x20000524+30*i
                put(m,row+21,0x11 if i<warned else 0)
                put(m,row+25,2 if i<waiting else 0)
                put(m,row+26,3)
            m.run(0x96ce)
            for _ in range(12):
                m.run(0x98a8)
            assert m.num(ag+34,2)==576 and m.num(ag+36,2)==target,(waiting,warned,m.num(ag+36,2))
    names=required(build["patch_version"])
    tests=[snapshot,wire]
    if full:
        tests.extend([settings,persistence,parity,validity,wait,voltage,priority,bank])
    assert len(names)==len(tests)
    rows=[]
    for name,test in zip(names,tests):
        try:
            test()
        except Exception as exc:
            raise AssertionError(name+': '+str(exc)) from exc
        rows.append(dict(name=name,passed=True))
    return rows
