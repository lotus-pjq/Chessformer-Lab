package cn.chessformer.lite;
import java.util.*;
import java.util.regex.*;
final class Game {
    final ArrayList<Chess> states=new ArrayList<>();
    final ArrayList<String> turns=new ArrayList<>(), san=new ArrayList<>();
    int index;
    Game(String fen){states.add(new Chess(fen));}
    Chess now(){return states.get(index);}
    void push(String m){
        Chess p=now();Chess.check(p.moves().contains(m));
        while(turns.size()>index){states.remove(turns.size());turns.remove(index);san.remove(index);}
        turns.add(m);san.add(p.san(m));states.add(p.play(m));index++;
    }
    String status(){
        Chess p=now();
        if(p.moves().isEmpty())return p.inCheck(p.white)?(p.white?"黑方将死获胜":"白方将死获胜"):"和棋 · 逼和";
        if(p.insufficient())return "和棋 · 子力不足";
        if(p.half>=100)return "和棋 · 五十回合";
        int count=1;String k=p.key();
        for(int i=index-2;i>=0&&i>=index-p.half;i-=2)if(k.equals(states.get(i).key())&&++count>=3)return "和棋 · 三次重复";
        return "";
    }
    String record(int n){
        StringBuilder sb=new StringBuilder();
        for(int i=0;i<n;i++)sb.append(' ').append(turns.get(i));
        return sb.toString();
    }
    String position(){
        String start=states.get(0).fen();
        return "position "+(start.equals(Chess.START)?"startpos":"fen "+start)+(index==0?"":" moves"+record(index));
    }
    String moves(int first){
        StringBuilder sb=new StringBuilder();
        for(int i=first;i<index;i++){
            Chess p=states.get(i);
            if(p.white||i==first)sb.append(p.full).append(p.white?". ":"... ");
            sb.append(san.get(i)).append(" ");
        }
        return sb.toString();
    }
    String pgn(int mode){
        String status=status(),result=status.isEmpty()?"*":status.startsWith("和")?"1/2-1/2":now().white?"0-1":"1-0";
        String start=states.get(0).fen();
        String player=mode==2?"Local":"Player";
        return "[Event \"Chessformer Lite\"]\n[Site \"Offline\"]\n[Date \"????.??.??\"]\n[Round \"-\"]\n[White \""+
            (mode==1?"Lc0 T1":player)+"\"]\n[Black \""+(mode==0?"Lc0 T1":player)+"\"]\n[Result \""+result+"\"]\n"+
            (start.equals(Chess.START)?"":"[SetUp \"1\"]\n[FEN \""+start+"\"]\n")+"\n"+moves(0)+result;
    }
    static Game read(String input){
        String s=input.trim();Chess.check(!s.isEmpty()&&s.length()<=64000);
        if(s.matches("^[1-8KQRBNPkqrbnp/]+\\s+[wb]\\s+.*"))return new Game(s);
        Matcher m=Pattern.compile("\\[FEN\\s+\"([^\"]+)\"\\]").matcher(s);
        Game g=new Game(m.find()?m.group(1):Chess.START);
        s=s.replaceAll("(?m);.*$|\\{[^}]*\\}|\\[[^\\]]*\\]|\\$\\d+"," ");
        for(int i=0;i<32&&s.contains("(");i++)s=s.replaceAll("\\([^()]*\\)"," ");
        s=s.replaceAll("\\d+\\.+"," ").trim();
        for(String z:s.split("\\s+")){
            if(z.matches("1-0|0-1|1/2-1/2|\\*"))break;
            if(z.isEmpty())continue;
            Chess.check(g.index<1000);
            z=z.replaceAll("[+#?!]","").replace('0','O');
            Chess p=g.now();String found=null;
            for(String u:p.moves()){
                if(u.equals(z)||p.san(u).replace("+","").replace("#","").equals(z)){found=u;break;}
            }
            if(found==null)throw new IllegalArgumentException("无法解析第 "+(g.index+1)+" 手");
            g.push(found);
        }
        Chess.check(g.index>0||input.contains("[FEN "));
        return g;
    }
}
