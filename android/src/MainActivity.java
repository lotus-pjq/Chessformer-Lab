package cn.chessformer.lite;

import android.app.*;
import android.content.*;
import android.graphics.*;
import android.graphics.drawable.*;
import android.net.Uri;
import android.os.*;
import android.text.TextUtils;
import android.view.*;
import android.widget.*;
import java.util.*;
import java.io.*;

public final class MainActivity extends Activity {
    static final int BG=0xff10191e,PANEL=0xff1c2a31,KEY=0xff273940,MINT=0xff87e2be,
        INK=0xffeff5f0,MUTE=0xffafc3c6,WARM=0xffffc983;
    static final String[] MODES={"我执白","我执黑","双方自由走棋与分析"};
    static final String[] LABELS={"快棋 · 1 秒","标准 · 3 秒","慢棋 · 8 秒","深入 · 20 秒","8 节点","32 节点","100 节点","256 节点"};
    static final String[] BUDGET={"movetime 1000","movetime 3000","movetime 8000","movetime 20000","nodes 8","nodes 32","nodes 100","nodes 256"};
    SharedPreferences prefs;
    Game game;
    Engine engine;
    Board board;
    LinearLayout root;
    TextView turn,seat,history,stat,wdl,lines,primary,undo,redo,setting,modeView;
    View win,draw,loss;
    int mode,budget,threads,serial;
    String backend,lastError="",export;
    boolean busy,foreground;
    final String[] pv=new String[3];
    int dp(float v){return Math.round(v*getResources().getDisplayMetrics().density);}
    LinearLayout.LayoutParams size(int w,int h){return new LinearLayout.LayoutParams(w,h);}
    LinearLayout.LayoutParams weight(float v,int h){return new LinearLayout.LayoutParams(0,h,v);}
    GradientDrawable bg(int color,int radius){
        GradientDrawable d=new GradientDrawable();d.setColor(color);d.setCornerRadius(dp(radius));return d;
    }
    TextView txt(String s,int sp,int color,boolean bold){
        TextView t=new TextView(this);t.setText(s);t.setTextSize(sp);t.setTextColor(color);
        t.setGravity(Gravity.CENTER_VERTICAL);t.setIncludeFontPadding(false);
        if(bold)t.setTypeface(Typeface.create("sans-serif-medium",Typeface.NORMAL));
        return t;
    }
    TextView action(String label,boolean main,Runnable click){
        TextView t=txt(label,14,main?BG:INK,true);t.setGravity(Gravity.CENTER);
        t.setBackground(new RippleDrawable(android.content.res.ColorStateList.valueOf(0x45778888),bg(main?MINT:KEY,12),null));
        t.setOnClickListener(v->click.run());t.setFocusable(true);return t;
    }
    LinearLayout row(){LinearLayout l=new LinearLayout(this);l.setGravity(Gravity.CENTER_VERTICAL);return l;}
    void gap(LinearLayout l,int n){l.addView(new Space(this),size(dp(n),dp(n)));}
    void block(View v,int h){root.addView(v,size(-1,h<0?h:dp(h)));}
    void enable(View v,boolean b){v.setEnabled(b);v.setAlpha(b?1:.38f);}
    @Override public void onCreate(Bundle saved){
        super.onCreate(saved);
        prefs=getSharedPreferences("lite",MODE_PRIVATE);
        mode=prefs.getInt("mode",0);threads=prefs.getInt("threads",2);
        backend=prefs.getString("backend","eigen");budget=prefs.getInt("budget",1);
        engine=new Engine(new File(getApplicationInfo().nativeLibraryDir,"liblc0.so"),getFilesDir(),()->getAssets().open(Engine.NET));
        try{
            game=new Game(prefs.getString("start",Chess.START));
            for(String s:prefs.getString("moves","").trim().split(" "))if(!s.isEmpty())game.push(s);
            game.index=Math.min(game.index,prefs.getInt("index",game.index));
        }catch(Exception ex){game=new Game(Chess.START);mode=0;}
        ScrollView scroll=new ScrollView(this);scroll.setBackgroundColor(BG);scroll.setFillViewport(true);
        root=new LinearLayout(this);root.setOrientation(LinearLayout.VERTICAL);root.setGravity(Gravity.CENTER_HORIZONTAL);
        root.setPadding(dp(14),dp(8),dp(14),dp(24));scroll.addView(root);setContentView(scroll);
        LinearLayout top=row();
        ImageView icon=new ImageView(this);icon.setImageResource(R.drawable.wn);top.addView(icon,size(dp(29),dp(29)));gap(top,6);
        top.addView(txt("Chessformer",20,INK,true),size(-2,-2));gap(top,7);
        TextView tag=txt("LITE",10,MINT,true);tag.setLetterSpacing(.1f);top.addView(tag,weight(1,-2));
        TextView menu=action("更多",false,this::menu);top.addView(menu,size(dp(64),dp(40)));block(top,46);
        LinearLayout pre=row();turn=txt("",16,INK,true);pre.addView(turn,weight(1,-1));
        seat=txt("",13,MUTE,false);pre.addView(seat,size(-2,-1));block(pre,39);
        board=new Board(this,this::choose);board.flip=prefs.getBoolean("flip",mode==1);
        board.setBackground(bg(PANEL,12));board.setClipToOutline(true);
        board.setLayoutParams(size(-1,-2));root.addView(board);
        history=txt("",14,MUTE,false);history.setSingleLine(true);history.setEllipsize(TextUtils.TruncateAt.START);
        history.setOnClickListener(v->show("当前棋谱",game.pgn(mode),true));block(history,40);
        LinearLayout controls=row();
        undo=action("悔棋",false,()->step(-1));redo=action("前进",false,()->step(1));
        primary=action("",true,()->{if(busy){stop();stat.setText("已停止 · 可继续搜索");refresh();}else if(!game.status().isEmpty())newGame();else search(bot());});
        controls.addView(undo,weight(1,dp(46)));gap(controls,7);controls.addView(redo,weight(1,dp(46)));gap(controls,7);
        controls.addView(action("翻转",false,()->{board.flip=!board.flip;board.invalidate();save();}),weight(1,dp(46)));
        gap(controls,7);controls.addView(primary,weight(1.55f,dp(46)));block(controls,46);
        gap(root,12);
        LinearLayout card=new LinearLayout(this);card.setOrientation(LinearLayout.VERTICAL);card.setBackground(bg(PANEL,17));
        card.setPadding(dp(14),dp(12),dp(14),dp(13));
        LinearLayout r=row();r.addView(txt("T1   /   CPU",13,MINT,true),weight(1,-2));
        setting=txt("",13,WARM,true);setting.setGravity(Gravity.CENTER);setting.setBackground(bg(KEY,9));
        setting.setOnClickListener(v->settings());r.addView(setting,size(dp(134),dp(36)));card.addView(r);
        stat=txt("",13,MUTE,false);card.addView(stat,size(-1,dp(31)));
        LinearLayout bar=row();bar.setBackground(bg(KEY,6));bar.setClipToOutline(true);
        win=new View(this);draw=new View(this);loss=new View(this);
        win.setBackgroundColor(MINT);draw.setBackgroundColor(0xff80959e);loss.setBackgroundColor(0xfff7ae78);
        bar.addView(win,weight(0,dp(7)));bar.addView(draw,weight(0,dp(7)));bar.addView(loss,weight(0,dp(7)));
        card.addView(bar,size(-1,dp(7)));
        wdl=txt("",13,INK,false);card.addView(wdl,size(-1,dp(32)));
        lines=txt("",14,INK,false);lines.setLineSpacing(dp(4),1f);lines.setTextIsSelectable(true);card.addView(lines,size(-1,-2));
        block(card,-2);gap(root,12);
        LinearLayout lower=row();
        lower.addView(action("新对局",false,this::newGame),weight(1,dp(45)));gap(lower,8);
        modeView=action("",false,()->selectMode(false));lower.addView(modeView,weight(1.3f,dp(45)));gap(lower,8);
        lower.addView(action("搜索设置",false,this::settings),weight(1,dp(45)));block(lower,45);
        if(saved!=null)export=saved.getString("export");
        clear();refresh();
    }
    void save(){
        prefs.edit().putInt("mode",mode).putInt("budget",budget).putInt("threads",threads).putString("backend",backend)
            .putBoolean("flip",board.flip).putString("start",game.states.get(0).fen()).putInt("index",game.index)
            .putString("moves",game.record(game.turns.size())).apply();
    }
    @Override protected void onSaveInstanceState(Bundle b){super.onSaveInstanceState(b);b.putString("export",export);}
    @Override protected void onStart(){super.onStart();foreground=true;refresh();if(bot())search(true);}
    @Override protected void onStop(){
        foreground=false;boolean was=busy;stop();engine.suspend();save();if(was)stat.setText("后台已暂停计算");super.onStop();
    }
    @Override protected void onDestroy(){engine.shutdown();super.onDestroy();}
    boolean bot(){return mode!=2&&game.now().white==(mode==1)&&game.status().isEmpty();}
    void stop(){serial++;engine.cancel();busy=false;}
    void clear(){
        board.reset();Arrays.fill(pv,null);
        stat.setText("本机推理  ·  "+threads+" 线程  ·  "+backend+"  ·  MCTS");
        wdl.setText("胜  —             和  —             负  —");
        ratio(0,0,0);lines.setText("点击「分析」查看候选走法与主变化");
    }
    void refresh(){
        Chess p=game.now();String end=game.status();
        board.game=game;board.enabled=!busy&&!bot()&&end.isEmpty();board.invalidate();
        turn.setText(!end.isEmpty()?end:busy?(bot()?"电脑思考中…":"正在分析…"):(p.white?"白方走棋":"黑方走棋")+(p.inCheck(p.white)?"  ·  将军":""));
        seat.setText((mode==2?"分析模式":MODES[mode])+"   /   第 "+p.full+" 回合");
        modeView.setText(mode==2?"分析模式":MODES[mode]);
        history.setText(game.index==0?"点选或拖动棋子  ·  点击此处查看棋谱":game.moves(Math.max(0,game.index-10)));
        primary.setText(busy?"停止":!end.isEmpty()?"再来一局":bot()?"继续思考":"分析");
        setting.setText(LABELS[budget]+"  ▾");
        enable(undo,game.index>0);enable(redo,game.index<game.turns.size());
    }
    void choose(String m){
        if(!board.enabled)return;
        if(game.now().moves().contains(m)){play(m);return;}
        new AlertDialog.Builder(this).setTitle("兵升变").setItems(new String[]{"后","车","象","马"},(d,i)->play(m+"qrbn".charAt(i))).show();
    }
    void play(String m){
        if(!game.now().moves().contains(m))return;
        game.push(m);clear();save();refresh();
        if(bot())search(true);
    }
    void step(int n){
        stop();game.index+=n;
        if(mode!=2&&bot()&&game.index+n>=0&&game.index+n<=game.turns.size())game.index+=n;
        clear();save();refresh();
    }
    void ratio(int w,int d,int l){
        win.setLayoutParams(weight(w,dp(7)));draw.setLayoutParams(weight(d,dp(7)));loss.setLayoutParams(weight(l,dp(7)));
    }
    static int field(List<String> fields,String key,int def){
        int i=fields.indexOf(key);return i<0?def:Integer.parseInt(fields.get(i+1));
    }
    void info(String text,Chess pos){
        try{
            List<String> a=Arrays.asList(text.split(" +"));int k=field(a,"multipv",1)-1;
            if(k<0||k>=3)return;
            if(k==0){
                stat.setText(String.format(Locale.US,"%s方  ·  %d 节点  ·  %d N/s  ·  %.1f 秒",pos.white?"白":"黑",field(a,"nodes",0),field(a,"nps",0),field(a,"time",0)/1000.0));
                int j=a.indexOf("wdl");
                if(j>=0){
                    int w=Integer.parseInt(a.get(j+1)),d=Integer.parseInt(a.get(j+2)),l=Integer.parseInt(a.get(j+3));
                    ratio(w,d,l);wdl.setText(String.format(Locale.US,"胜 %.1f%%       和 %.1f%%       负 %.1f%%",w/10.,d/10.,l/10.));
                }
            }
            String score=a.contains("mate")?"#"+field(a,"mate",0):String.format(Locale.US,"%+.2f",field(a,"cp",0)/100.);
            int j=a.indexOf("pv")+1;
            StringBuilder s=new StringBuilder((k+1)+"    "+score+"     ");
            Chess q=pos;
            for(int i=j;i<a.size()&&i<j+6;i++){
                String m=a.get(i);if(!q.moves().contains(m))break;
                s.append(q.san(m)).append("  ");q=q.play(m);
            }
            pv[k]=s.toString();
            StringBuilder out=new StringBuilder();
            for(String v:pv)if(v!=null){if(out.length()>0)out.append('\n');out.append(v);}
            lines.setText(out);
        }catch(RuntimeException ignored){engine.record("Skipped incomplete PV");}
    }
    void search(boolean auto){
        if(!foreground||busy||!game.status().isEmpty())return;
        clear();busy=true;final int id=++serial;final Chess pos=game.now();
        stat.setText("正在准备 T1  ·  "+threads+" 线程  ·  "+backend);lines.setText("等待引擎返回主变化…");refresh();
        engine.search(game.position(),BUDGET[budget],threads,backend,auto?1:3,(type,s)->runOnUiThread(()->{
            if(id!=serial||!foreground||game.now()!=pos)return;
            if(type.equals("info")){info(s,pos);return;}
            busy=false;
            if(type.equals("error")||!pos.moves().contains(s)){
                lastError=type.equals("error")?s:"引擎返回非法走法 "+s;
                stat.setText("搜索失败  ·  更多 → 运行诊断");lines.setText(lastError);refresh();return;
            }
            if(auto){
                game.push(s);board.reset();save();
                if(pv[0]==null)lines.setText("电脑走了 "+pos.san(s));
            }else{
                board.arrow=s;
                if(pv[0]==null)lines.setText("推荐 "+pos.san(s));
            }
            refresh();
        }));
    }
    void settings(){
        LinearLayout box=new LinearLayout(this);box.setOrientation(LinearLayout.VERTICAL);box.setPadding(dp(22),dp(8),dp(22),dp(8));
        Spinner time=picker(box,"每步预算",LABELS,budget);
        Spinner th=picker(box,"CPU 搜索线程",new String[]{"1 线程","2 线程","3 线程","4 线程"},threads-1);
        Spinner be=picker(box,"神经网络后端",new String[]{"Eigen","OpenBLAS"},backend.equals("eigen")?0:1);
        box.addView(txt("首次加载模型另需时间。长时间搜索会增加耗电和发热。",13,MUTE,false));
        new AlertDialog.Builder(this).setTitle("搜索设置").setView(box).setNegativeButton("取消",null).setPositiveButton("保存",(d,i)->{
            stop();budget=time.getSelectedItemPosition();threads=th.getSelectedItemPosition()+1;backend=be.getSelectedItemPosition()==0?"eigen":"blas";
            clear();save();refresh();if(bot())search(true);
        }).show();
    }
    Spinner picker(LinearLayout box,String name,String[] options,int selected){
        box.addView(txt(name,14,MINT,true));Spinner sp=new Spinner(this);
        sp.setAdapter(new ArrayAdapter<>(this,android.R.layout.simple_spinner_dropdown_item,options));sp.setSelection(selected);box.addView(sp,size(-1,dp(53)));return sp;
    }
    void newGame(){selectMode(true);}
    void selectMode(boolean reset){
        new AlertDialog.Builder(this).setTitle(reset?"新对局 · 替换当前棋局":"切换当前对局模式")
            .setItems(MODES,(d,i)->{
                stop();mode=i;if(reset)game=new Game(Chess.START);
                board.flip=i==1;clear();save();refresh();if(bot())search(true);
            }).setNegativeButton("取消",null).show();
    }
    void toast(String s){Toast.makeText(this,s,Toast.LENGTH_SHORT).show();}
    void copy(String s){((ClipboardManager)getSystemService(CLIPBOARD_SERVICE)).setPrimaryClip(ClipData.newPlainText("Chessformer",s));toast("已复制");}
    void show(String name,String text,boolean copyable){
        TextView v=txt(text,15,INK,false);v.setTextIsSelectable(true);v.setPadding(dp(22),dp(14),dp(22),dp(14));
        ScrollView scroll=new ScrollView(this);scroll.addView(v);
        AlertDialog.Builder b=new AlertDialog.Builder(this).setTitle(name).setView(scroll).setPositiveButton("关闭",null);
        if(copyable)b.setNeutralButton("复制",(d,i)->copy(text));b.show();
    }
    void paste(){
        EditText t=new EditText(this);t.setHint("粘贴 FEN、单局 PGN 或 UCI 走法");t.setMinLines(3);t.setMaxLines(9);t.setTextSize(15);
        t.setPadding(dp(22),dp(10),dp(22),dp(10));
        AlertDialog a=new AlertDialog.Builder(this).setTitle("导入并替换当前棋局").setView(t).setPositiveButton("导入",null).setNegativeButton("取消",null).show();
        a.getButton(-1).setOnClickListener(v->{
            try{
                Game g=Game.read(t.getText().toString());stop();game=g;mode=2;board.flip=false;clear();refresh();save();a.dismiss();
            }catch(Exception ex){t.setError("无法识别，请检查棋局和走法");}
        });
    }
    void menu(){
        new AlertDialog.Builder(this).setTitle("棋局与工具").setItems(new String[]{"新对局","切换执棋方或分析模式","复制 FEN","查看或复制 PGN","保存 PGN 文件","粘贴 FEN / PGN / UCI","运行诊断","使用说明与许可"},(d,i)->{
            switch(i){
                case 0:newGame();break;
                case 1:selectMode(false);break;
                case 2:copy(game.now().fen());break;
                case 3:show("当前棋谱",game.pgn(mode),true);break;
                case 4:
                    export=game.pgn(mode);
                    try{startActivityForResult(new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("application/x-chess-pgn").putExtra(Intent.EXTRA_TITLE,"Chessformer-"+System.currentTimeMillis()+".pgn"),13);}
                    catch(Exception ex){show("请复制棋谱",export,true);}break;
                case 5:paste();break;
                case 6:show("运行诊断","Chessformer Lite 1.0\nAndroid API "+Build.VERSION.SDK_INT+" · "+Arrays.toString(Build.SUPPORTED_ABIS)+
                    "\nLc0 0.32.1 · "+backend+" × "+threads+"\n"+Engine.NET+"\n上次错误："+(lastError.isEmpty()?"无":lastError)+"\n\n"+engine.report(),true);break;
                case 7:
                    try(BufferedReader in=new BufferedReader(new InputStreamReader(getAssets().open("NOTICE.txt"),"UTF-8"))){
                        StringBuilder b=new StringBuilder();String s;while((s=in.readLine())!=null)b.append(s).append('\n');show("Chessformer Lite",b.toString(),false);
                    }catch(Exception ignored){}break;
            }
        }).show();
    }
    @Override protected void onActivityResult(int request,int result,Intent data){
        super.onActivityResult(request,result,data);
        if(request==13&&result==RESULT_OK&&data!=null&&export!=null){
            try(OutputStream out=getContentResolver().openOutputStream(data.getData(),"wt")){
                out.write(export.getBytes("UTF-8"));toast("棋谱已保存");
            }catch(Exception ex){show("保存失败，可复制棋谱",export,true);}
        }
    }
}
