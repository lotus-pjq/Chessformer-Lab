package cn.chessformer.lite;
import java.io.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;
public class Verify {
    static long perft(Chess c,int depth){
        if(depth==1)return c.moves().size();
        long n=0;
        for(String m:c.moves())n+=perft(c.play(m),depth-1);
        return n;
    }
    static void count(String fen,int d,int expected){
        long n=perft(new Chess(fen),d);System.out.println("perft "+d+" = "+n);Chess.check(n==expected);
    }
    public static void main(String[] args)throws Exception{
        count(Chess.START,4,197281);
        count("r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",3,97862);
        count("8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",4,43238);
        count("r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1",3,9467);
        count("rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8",3,62379);
        Game g=Game.read("1. e4 (1. d4 d5) e5 2.Nf3 Nc6 3.Bb5 a6 4.Ba4 Nf6 5.O-O Be7 *");
        Chess.check(g.now().fen().equals(Game.read(g.pgn(0)).now().fen()));
        Chess.check(Game.read("f3 e5 g4 Qh4#").status().startsWith("黑方"));
        Chess.check(Game.read("Nf3 Nf6 Ng1 Ng8 Nf3 Nf6 Ng1 Ng8").status().contains("重复"));
        Chess.check(Game.read("e4 a6 e5 d5 exd6").now().b[Chess.sq("d5")]==0);
        Chess.check(Game.read("7k/P7/8/8/8/8/8/7K w - - 0 1").now().moves().contains("a7a8n"));
        System.out.println("Rules and PGN OK");
        if(args.length==0)return;
        File dir=new File(args[1]);dir.mkdirs();
        Engine e=new Engine(new File(args[0]),dir,()->new FileInputStream(args[2]));
        try{
            for(String backend:new String[]{"eigen","blas"}){
                CountDownLatch latch=new CountDownLatch(1);
                AtomicBoolean ok=new AtomicBoolean(false),stale=new AtomicBoolean(false);
                e.search("position startpos","movetime 10000",2,backend,1,(t,v)->{if(t.equals("move"))stale.set(true);});
                Thread.sleep(1100);
                e.cancel();
                e.search(g.position(),"nodes 8",2,backend,3,(t,v)->{
                    if(t.equals("info"))return;
                    System.out.println(backend+" "+t+" "+v);
                    ok.set(t.equals("move")&&g.now().moves().contains(v));latch.countDown();
                });
                latch.await(35,TimeUnit.SECONDS);
                System.out.println(e.report());
                Chess.check(ok.get()&&!stale.get()&&e.report().contains(" wdl "));
            }
        }finally{e.shutdown();}
        System.out.println("CPU search and cancellation OK");
    }
}
