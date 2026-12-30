package cn.chessformer.lite;
import java.util.*;

final class Chess {
    static final String START="rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";
    static final String PIECES="KQRBNPkqrbnp";
    static final int[][] DIR={{1,0},{0,1},{-1,0},{0,-1},{1,1},{1,-1},{-1,1},{-1,-1},
        {1,2},{1,-2},{-1,2},{-1,-2},{2,1},{2,-1},{-2,1},{-2,-1}};
    char[] b=new char[64];
    boolean white;
    int ep=-1,half,full;
    String rights;
    List<String> legal;
    private Chess(){}
    static boolean light(char p){return p>='A'&&p<='Z';}
    static String name(int i){return ""+(char)('a'+i%8)+(char)('1'+i/8);}
    static int sq(String s){return s.charAt(0)-'a'+8*(s.charAt(1)-'1');}
    static int from(String m){return sq(m);}
    static int to(String m){return sq(m.substring(2));}
    static void check(boolean ok){if(!ok)throw new IllegalArgumentException("局面或走法无效");}
    Chess(String fen){
        String[] t=fen.trim().split("\\s+");
        check(t.length==6);
        String[] rows=t[0].split("/",-1);
        check(rows.length==8 && t[1].matches("[wb]") && t[2].matches("-|K?Q?k?q?"));
        int wk=0,bk=0;
        for(int r=0;r<8;r++){
            int x=0;
            for(char p:rows[7-r].toCharArray()){
                if(p>='1'&&p<='8'){x+=p-'0';continue;}
                check(x<8&&PIECES.indexOf(p)>=0);
                if(p=='K')wk++;
                if(p=='k')bk++;
                if(Character.toLowerCase(p)=='p')check(r!=0&&r!=7);
                b[8*r+x++]=p;
            }
            check(x==8);
        }
        white=t[1].equals("w");rights=t[2].replace("-","");
        half=Integer.parseInt(t[4]); full=Integer.parseInt(t[5]);
        check(half>=0&&half<=100000&&full>0&&full<=1000000&&wk==1&&bk==1&&!inCheck(!white));
        for(char c:rights.toCharArray()){
            int home=light(c)?0:56;
            check(b[home+4]==(home==0?'K':'k')&&b[home+("Kk".indexOf(c)>=0?7:0)]==(home==0?'R':'r'));
        }
        if(!t[3].equals("-")){
            check(t[3].matches(white?"[a-h]6":"[a-h]3"));
            ep=sq(t[3]);int f=white?8:-8;
            check(b[ep]==0&&b[ep-f]==(white?'p':'P')&&b[ep+f]==0);
        }
    }
    String fen(){
        StringBuilder s=new StringBuilder();
        for(int r=7;r>=0;r--){
            int n=0;
            for(int x=0;x<8;x++){
                char p=b[8*r+x];
                if(p==0)n++;
                else {if(n>0)s.append(n);n=0;s.append(p);}
            }
            if(n>0)s.append(n);
            if(r>0)s.append('/');
        }
        return s+(white?" w ":" b ")+(rights.isEmpty()?"-":rights)+" "+(ep<0?"-":name(ep))+" "+half+" "+full;
    }
    String key(){
        String[] t=fen().split(" ");
        boolean can=false;
        if(ep>=0)for(String m:moves())if(to(m)==ep&&Character.toLowerCase(b[from(m)])=='p')can=true;
        return t[0]+t[1]+t[2]+(can?t[3]:"-");
    }
    boolean inCheck(boolean side){
        for(int i=0;i<64;i++)if(b[i]==(side?'K':'k'))return attacked(i,!side);
        return true;
    }
    boolean attacked(int i,boolean by){
        for(int d=0;d<16;d++){
            int dx=DIR[d][0],dy=DIR[d][1],x=i%8,y=i/8;
            for(int j=1;j<8;j++){
                x+=dx;y+=dy;
                if(x<0||x>=8||y<0||y>=8)break;
                char p=b[y*8+x];
                if(p!=0){
                    if(light(p)==by){
                        char k=Character.toLowerCase(p);
                        if(d>=8){if(k=='n')return true;}
                        else if(k=='q'||(d<4?k=='r':k=='b')||(j==1&&(k=='k'||(k=='p'&&d>=4&&dy==(by?-1:1)))))return true;
                    }
                    break;
                }
                if(d>=8)break;
            }
        }
        return false;
    }
    void add(int i,int j){
        String move=name(i)+name(j);
        if(Character.toLowerCase(b[i])=='p'&&(j<8||j>=56)){
            for(char p:"qrbn".toCharArray())test(move+p);
        }else test(move);
    }
    void test(String m){if(!play(m).inCheck(white))legal.add(m);}
    List<String> moves(){
        if(legal!=null)return legal;
        legal=new ArrayList<>();
        for(int i=0;i<64;i++){
            if(b[i]==0||light(b[i])!=white)continue;
            char k=Character.toLowerCase(b[i]);int x=i%8,y=i/8;
            if(k=='p'){
                int f=white?8:-8;
                if(b[i+f]==0){add(i,i+f);if(y==(white?1:6)&&b[i+2*f]==0)add(i,i+2*f);}
                for(int a=-1;a<=1;a+=2){
                    int j=i+f+a;
                    if(x+a>=0&&x+a<8&&(j==ep||(b[j]!=0&&light(b[j])!=white)))add(i,j);
                }
                continue;
            }
            if(k=='k'&&!attacked(i,!white)){
                if(rights.contains(white?"K":"k")&&b[i+1]==0&&b[i+2]==0&&!attacked(i+1,!white))add(i,i+2);
                if(rights.contains(white?"Q":"q")&&b[i-1]==0&&b[i-2]==0&&b[i-3]==0&&!attacked(i-1,!white))add(i,i-2);
            }
            for(int d=k=='n'?8:k=='b'?4:0;d<(k=='n'?16:k=='r'?4:8);d++){
                int u=x,v=y;
                for(;;){
                    u+=DIR[d][0];v+=DIR[d][1];
                    if(u<0||u>=8||v<0||v>=8)break;
                    int j=u+8*v;
                    if(b[j]==0||light(b[j])!=white)add(i,j);
                    if(b[j]!=0||k=='n'||k=='k')break;
                }
            }
        }
        return legal;
    }
    // Only for moves generated by this position.
    Chess play(String m){
        Chess a=new Chess();a.b=b.clone();a.white=!white;a.rights=rights;
        int i=from(m),j=to(m);char k=Character.toLowerCase(b[i]);
        a.full=full+(white?0:1);a.half=k=='p'||b[j]!=0?0:half+1;
        a.b[j]=m.length()==5?(white?Character.toUpperCase(m.charAt(4)):m.charAt(4)):b[i];
        a.b[i]=0;
        if(k=='p'){
            if(j==ep)a.b[j+(white?-8:8)]=0;
            if(Math.abs(i-j)==16)a.ep=(i+j)/2;
        }
        if(k=='k'){
            a.rights=white?rights.replace("K","").replace("Q",""):rights.replace("k","").replace("q","");
            if(Math.abs(i-j)==2){
                int rook=i+(j>i?3:-4);
                a.b[(i+j)/2]=b[rook];a.b[rook]=0;
            }
        }
        if(i==0||j==0)a.rights=a.rights.replace("Q","");
        if(i==7||j==7)a.rights=a.rights.replace("K","");
        if(i==56||j==56)a.rights=a.rights.replace("q","");
        if(i==63||j==63)a.rights=a.rights.replace("k","");
        return a;
    }
    boolean insufficient(){
        int knights=0,bishops=0,colors=0;
        for(int i=0;i<64;i++)switch(Character.toLowerCase(b[i])){
            case 'q':case 'p':case 'r':return false;
            case 'n':knights++;break;
            case 'b':bishops++;colors|=1<<((i%8+i/8)%2);break;
        }
        return knights+bishops<=1||(knights==0&&colors!=3);
    }
    String san(String m){
        int i=from(m),j=to(m);char k=Character.toUpperCase(b[i]);
        String s="";
        if(k=='K'&&Math.abs(i-j)==2)s=j>i?"O-O":"O-O-O";
        else{
            boolean cap=b[j]!=0||(k=='P'&&j==ep);
            if(k!='P'){
                s+=k;boolean conflict=false,file=false,rank=false;
                for(String other:moves()){
                    int z=from(other);
                    if(z!=i&&b[z]==b[i]&&to(other)==j){conflict=true;file|=z%8==i%8;rank|=z/8==i/8;}
                }
                if(conflict)s+=!file?name(i).substring(0,1):!rank?name(i).substring(1):name(i);
            }else if(cap)s+=name(i).charAt(0);
            if(cap)s+="x";
            s+=name(j);
            if(m.length()==5)s+="="+Character.toUpperCase(m.charAt(4));
        }
        Chess a=play(m);if(a.inCheck(a.white))s+=a.moves().isEmpty()?"#":"+";
        return s;
    }
}
