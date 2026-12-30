package cn.chessformer.lite;
import android.content.*;
import android.graphics.*;
import android.view.*;
import java.util.*;

final class Board extends View {
    final Paint pen=new Paint(Paint.ANTI_ALIAS_FLAG|Paint.FILTER_BITMAP_FLAG);
    final HashMap<Character,Bitmap> pieces=new HashMap<>();
    Game game;
    int selection=-1,down=-1;
    String arrow="";
    boolean flip,enabled;
    interface Move {void choose(String uci);}
    final Move callback;
    Board(Context c,Move callback){
        super(c);this.callback=callback;
        int[] ids={R.drawable.wk,R.drawable.wq,R.drawable.wr,R.drawable.wb,R.drawable.wn,R.drawable.wp,
                   R.drawable.bk,R.drawable.bq,R.drawable.br,R.drawable.bb,R.drawable.bn,R.drawable.bp};
        for(int i=0;i<12;i++)pieces.put(Chess.PIECES.charAt(i),BitmapFactory.decodeResource(getResources(),ids[i]));
        setContentDescription("国际象棋棋盘，点选棋子再点目标格，或拖动到目标格");
    }
    @Override protected void onMeasure(int w,int h){
        int max=(int)Math.min(getResources().getDisplayMetrics().heightPixels*.52f,570*getResources().getDisplayMetrics().density);
        int a=Math.min(MeasureSpec.getSize(w),Math.max((int)(getResources().getDisplayMetrics().density*294),max));setMeasuredDimension(a,a);
    }
    int rotate(int i){return flip?i^7:i^56;}
    int square(float x,float y){
        if(x<0||y<0||x>=getWidth()||y>=getHeight())return -1;
        return rotate((int)(x*8/getWidth())+8*(int)(y*8/getHeight()));
    }
    void reset(){selection=-1;down=-1;arrow="";invalidate();}
    @Override public boolean onTouchEvent(MotionEvent e){
        if(!enabled)return false;
        int i=square(e.getX(),e.getY());
        switch(e.getActionMasked()){
            case MotionEvent.ACTION_DOWN:down=i;getParent().requestDisallowInterceptTouchEvent(true);return true;
            case MotionEvent.ACTION_CANCEL:down=-1;return true;
            case MotionEvent.ACTION_UP:
                getParent().requestDisallowInterceptTouchEvent(false);
                if(i<0||down<0)return true;
                Chess p=game.now();
                if(down!=i&&p.b[down]!=0&&Chess.light(p.b[down])==p.white)selection=down;
                if(p.b[i]!=0&&Chess.light(p.b[i])==p.white)selection=selection==i?-1:i;
                else if(selection>=0){
                    String uci=Chess.name(selection)+Chess.name(i);
                    for(String m:p.moves())if(m.startsWith(uci)){selection=-1;callback.choose(uci);invalidate();return true;}
                    selection=-1;
                }
                invalidate();return true;
        }
        return true;
    }
    @Override protected void onDraw(Canvas c){
        if(game==null)return;
        Chess pos=game.now();float a=getWidth()/8f;
        String last=game.index==0?"":game.turns.get(game.index-1);
        boolean checked=pos.inCheck(pos.white);
        pen.setTextSize(a*.19f);pen.setTypeface(Typeface.DEFAULT_BOLD);
        boolean[] dots=new boolean[64];
        if(selection!=-1)for(String m:pos.moves())if(Chess.from(m)==selection)dots[Chess.to(m)]=true;
        for(int r=0;r<8;r++)for(int f=0;f<8;f++){
            int i=rotate(8*r+f);float x=f*a,y=r*a;char p=pos.b[i];boolean pale=(r+f)%2==0;
            pen.setColor(pale?0xffedf0dd:0xff669489);
            if(!last.isEmpty()&&(Chess.from(last)==i||Chess.to(last)==i))pen.setColor(pale?0xffebe998:0xffb1c966);
            if(checked&&p==(pos.white?'K':'k'))pen.setColor(0xffeb8579);
            if(selection==i)pen.setColor(0xffefc267);
            c.drawRect(x,y,x+a+.5f,y+a+.5f,pen);
            pen.setColor(pale?0xff50796d:0xffecf3e0);
            if(f==0)c.drawText(""+(i/8+1),x+a*.04f,y+a*.18f,pen);
            if(r==7)c.drawText(""+(char)('a'+i%8),x+a*.84f,y+a*.95f,pen);
            if(p!=0)c.drawBitmap(pieces.get(p),null,new RectF(x+a*.055f,y+a*.055f,x+a*.945f,y+a*.945f),pen);
            if(dots[i]){
                pen.setColor(0x88223d37);
                if(p!=0){pen.setStyle(Paint.Style.STROKE);pen.setStrokeWidth(.085f*a);}
                c.drawCircle(x+a/2,y+a/2,a*(p==0?.145f:.44f),pen);
                pen.setStyle(Paint.Style.FILL);
            }
        }
        if(arrow.length()>=4&&selection<0){
            int i=rotate(Chess.from(arrow)),j=rotate(Chess.to(arrow));
            float x=a*(i%8+.5f),y=a*(i/8+.5f),dx=a*(j%8-i%8),dy=a*(j/8-i/8);
            float length=(float)Math.hypot(dx,dy);
            c.save();c.translate(x,y);c.rotate((float)Math.toDegrees(Math.atan2(dy,dx)));
            Path path=new Path();path.moveTo(0,-a*.068f);path.lineTo(length-a*.39f,-a*.068f);
            path.lineTo(length-a*.39f,-a*.21f);path.lineTo(length,0);path.lineTo(length-a*.39f,a*.21f);
            path.lineTo(length-a*.39f,a*.068f);path.lineTo(0,a*.068f);path.close();pen.setColor(0xddda7824);c.drawPath(path,pen);c.restore();
        }
    }
}
