package cn.chessformer.lite;
import java.io.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import java.security.MessageDigest;

final class Engine {
    static final String NET="t1-256x10-distilled-swa-2432500.pb.gz";
    static final String HASH="bc27a6cae8ad36f2b9a80a6ad9dabb0d6fda25b1e7f481a79bc359e14f563406";
    interface Source {InputStream open() throws IOException;}
    interface Result {void update(String type,String detail);}
    final File binary,home;
    final Source source;
    private final ExecutorService worker=Executors.newSingleThreadExecutor();
    private final AtomicInteger epoch=new AtomicInteger();
    private Process p;
    private BufferedWriter input;
    private BlockingQueue<String> queue;
    private int usedThreads;
    private String usedBackend;
    private boolean verified;
    private final ArrayDeque<String> log=new ArrayDeque<>();
    Engine(File binary,File home,Source source){this.binary=binary;this.home=home;this.source=source;}
    synchronized void record(String s){
        if(log.size()>=65)log.removeFirst();
        log.addLast(s);
    }
    synchronized String report(){
        StringBuilder b=new StringBuilder();
        for(String s:log)b.append(s).append("\n");
        return b.toString();
    }
    private boolean digest(InputStream stream,File copy)throws Exception{
        MessageDigest d=MessageDigest.getInstance("SHA-256");
        try(InputStream in=stream;OutputStream out=copy==null?null:new FileOutputStream(copy)){
            byte[] buf=new byte[65536];int n;
            while((n=in.read(buf))!=-1){d.update(buf,0,n);if(out!=null)out.write(buf,0,n);}
        }
        StringBuilder h=new StringBuilder();
        for(byte a:d.digest())h.append(String.format(Locale.US,"%02x",a&255));
        return HASH.equals(h.toString());
    }
    private File weights()throws Exception{
        File net=new File(home,NET);
        if(!verified||!net.isFile()){
            if(!net.isFile()||!digest(new FileInputStream(net),null)){
                File tmp=new File(home,NET+".part");
                if(!digest(source.open(),tmp)||!tmp.renameTo(net))throw new IOException("无法写入或校验 T1，请检查可用空间");
            }
            record("T1 SHA-256 OK "+HASH);verified=true;
        }
        return net;
    }
    private void send(String s)throws IOException{
        input.write(s);input.newLine();input.flush();
        if(!s.startsWith("position "))record("> "+s);
    }
    private void close(){
        if(p!=null){
            try{send("quit");input.close();}catch(Exception ignored){}
            p.destroy();p=null;
        }
    }
    private String next(long deadline)throws Exception{
        if(System.nanoTime()>deadline)throw new IOException("引擎超时，请缩小搜索预算或切换后端");
        String s=queue.poll(100,TimeUnit.MILLISECONDS);
        if(s==null)return "";
        if(s.equals("\u0000"))throw new IOException("引擎进程已退出，请检查诊断或切换后端");
        if(!s.startsWith("option ")&&!s.contains("tzdata"))record(s);
        if(s.startsWith("error ")||s.startsWith("Exception")||s.startsWith("ERROR"))throw new IOException(s);
        return s;
    }
    private void until(String marker,int id)throws Exception{
        long limit=System.nanoTime()+60000000000L;
        while(!next(limit).equals(marker))if(epoch.get()!=id)throw new InterruptedException();
    }
    private void start(int id,int threads,String backend)throws Exception{
        if(p!=null&&usedThreads==threads&&backend.equals(usedBackend))return;
        close();
        File net=weights();
        if(epoch.get()!=id)throw new InterruptedException();
        usedBackend=backend;usedThreads=threads;
        if(!binary.canExecute())throw new IOException("未找到可执行的 ARM64 引擎，检查安装环境");
        ProcessBuilder pb=new ProcessBuilder(binary.getAbsolutePath(),"--backend="+backend,
            "--weights="+net.getAbsolutePath(),"--threads="+threads,"--minibatch-size=1",
            "--backend-opts=batch_size=4","--nncache=8192","--move-overhead=0");
        pb.directory(home).redirectErrorStream(true);
        pb.environment().put("OPENBLAS_NUM_THREADS","1");
        record(backend+" / "+threads+" threads");
        p=pb.start();
        final Process process=p;
        final BlockingQueue<String> q=new LinkedBlockingQueue<>();queue=q;
        input=new BufferedWriter(new OutputStreamWriter(p.getOutputStream(),"UTF-8"));
        Thread reader=new Thread(()->{
            try(BufferedReader r=new BufferedReader(new InputStreamReader(process.getInputStream(),"UTF-8"))){
                String s;while((s=r.readLine())!=null)q.offer(s);
            }catch(IOException ignored){}finally{q.offer("\u0000");}
        },"Lc0-UCI");
        reader.setDaemon(true);reader.start();
        send("uci");until("uciok",id);
        send("setoption name UCI_ShowWDL value true");
        send("isready");until("readyok",id);
    }
    void search(String position,String budget,int threads,String backend,int pv,Result result){
        final int id=epoch.incrementAndGet();
        worker.execute(()->{
            if(id!=epoch.get())return;
            try{
                start(id,threads,backend);
                if(id!=epoch.get())return;
                send("setoption name MultiPV value "+pv);
                send("ucinewgame");
                send("isready");until("readyok",id);
                send(position);
                send("go "+budget);
                long limit=System.nanoTime()+((budget.startsWith("nodes")?300L:90L)*1000000000L);
                boolean stopped=false;
                for(;;){
                    if(id!=epoch.get()&&!stopped){
                        stopped=true;send("stop");limit=System.nanoTime()+4000000000L;
                    }
                    String s=next(limit);
                    if(s.startsWith("bestmove ")){
                        if(id==epoch.get())result.update("move",s.split(" ")[1]);
                        return;
                    }
                    if(id==epoch.get()&&s.startsWith("info ")&&s.contains(" pv "))result.update("info",s);
                }
            }catch(Exception ex){
                record(ex.toString());close();
                if(id==epoch.get())result.update("error",ex.getMessage()==null?ex.toString():ex.getMessage());
            }
        });
    }
    void cancel(){epoch.incrementAndGet();}
    void suspend(){cancel();worker.execute(this::close);}
    void shutdown(){suspend();worker.shutdown();}
}
