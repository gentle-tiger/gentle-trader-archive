// 화면 구경용 가짜 서버. 모든 값은 지어낸 예시이고 증권사에 연결하지 않는다.
import http from 'node:http';
import { createHash } from 'node:crypto';
const now=new Date().toISOString(), day=n=>new Date(Date.now()-n*864e5).toISOString();
const S=[[1,'000660','예시종목 A'],[2,'005930','예시종목 B'],[3,'000001','예시종목 C']].map(([id,ticker,name])=>({id,ticker,name,market:'KOSPI',is_active:true,trading_enabled:id<3,allocation_pct:id<3?50:0}));
const base=t=>({'000660':200000,'005930':70000}[t]||30000);
function candles(t,n,step){let p=base(t),r=[];for(let i=n;i>0;i--){const o=p,c=Math.round(o*(1+Math.sin(i/7)*.012+Math.sin(i*2.3)*.01));r.push({open_time:new Date(Date.now()-i*step).toISOString().slice(0,19),open:o,high:Math.round(Math.max(o,c)*1.008),low:Math.round(Math.min(o,c)*.992),close:c,volume:1e6+Math.round(Math.abs(Math.sin(i))*2e6)});p=c}return r}
const price=t=>({ticker:t,price:base(t),change:1000,change_pct:1.2,volume:2345678,high:base(t)*1.01,low:base(t)*.99,open:base(t)});
const types=[{strategy_type:'dca_scalping',label:'예시 전략',default_params:{take_profit_pct:1.5}}];
const strat=S.slice(0,2).map(s=>({id:s.id,stock_id:s.id,name:'예시 전략 '+s.id,description:'가짜 데이터',mode:'MOCK',status:'ACTIVE',strategy_type:'dca_scalping',params:{take_profit_pct:1.5},activated_at:day(5),days_active:5,created_at:day(9),updated_at:now}));
const trades=[1,2,3,4].map(i=>({id:i,order_id:i,stock_id:1,mode:'MOCK',trade_type:i%2?'BUY':'SELL',price:200000+i*500,quantity:2,commission:60,tax:0,realized_pnl:i%2?0:9000,executed_at:day(i)}));
const orders=trades.map(t=>({id:t.id,stock_id:1,mode:'MOCK',order_type:t.trade_type,price:t.price,quantity:2,filled_quantity:2,status:'FILLED',kis_order_no:null,idempotency_key:'x'+t.id,created_at:t.executed_at}));
const sector=[{category:'fabrication',label:'예시 그룹',stocks:S.map(s=>({...s,category:'fabrication'}))}];
const steps={D:864e5,W:6048e5,M:2592e6,'60m':36e5,'30m':18e5,'10m':6e5,'5m':3e5};
const ins=(id,type,title,hypothesis,status)=>({id,ticker:'000660',mode:'MOCK',trade_date:day(id).slice(0,10),insight_type:type,title,description:'화면 확인용 예시',day_summary:null,actual_trades:null,ideal_scenario:null,gap_amount:null,hypothesis,expected_outcome:null,validation_status:status,validation_result:null,validated_at:null,validate_after:null,ai_review:null,ai_review_at:null,conclusion:null,conclusion_at:null,confidence:60,created_at:day(id)});
const insights=[ins(1,'PARAM_TUNE','[예시] 매수 기준가 변경','기준가를 고정하면 매수 기회가 생긴다','VALIDATED'),ins(2,'MISSED_BUY','[예시] 반등 확인이 늦음','1분봉 확인을 더하면 진입이 빨라진다','OBSERVING')];
function get(p,q){let m;
 if(p==='/trading/status')return{is_running:true,mode:'MOCK',uptime_seconds:5400,last_signal:null,current_price:200000};
 if(p==='/stocks')return S; if(p==='/stocks/trading')return S.filter(s=>s.trading_enabled);
 if(p==='/stocks/with-strategies')return{items:S.map(s=>({stock:s,strategies:strat.filter(x=>x.stock_id===s.id)}))};
 if(m=p.match(/^\/candles\/(\w+)\/(\w+)/))return candles(m[1],+q.get('limit')||90,steps[m[2]]||864e5);
 if(m=p.match(/^\/market\/minute-candles\/(\w+)/))return candles(m[1],100,6e4);
 if(m=p.match(/^\/market\/candles\/(\w+)/))return candles(m[1],90,864e5);
 if(m=p.match(/^\/market\/price\/(\w+)/))return price(m[1]);
 if(p==='/balance')return{total_eval:10000000,available_cash:6000000,total_pnl:120000,stocks_eval:4000000,holdings:[{ticker:'000660',name:'예시종목 A',quantity:20,avg_price:194000,current_price:200000,pnl:120000,pnl_pct:3.1}]};
 if(p==='/trades/daily-pnl')return{daily:[0,1,2,3,4,5,6].map(i=>({date:day(i).slice(0,10),trades:2,pnl:Math.round(Math.cos(i)*30000),commission:300,tax:200,volume:4})),cumulative_pnl:85000,cumulative_commission:2100,cumulative_tax:1400,net_profit:81500};
 if(p==='/trades')return trades; if(p==='/orders')return orders;
 if(p==='/strategies')return{total:strat.length,items:strat}; if(p==='/strategies/types')return{types};
 if(p==='/insights')return{total:2,items:insights};
 if(p==='/tf-breakdown')return{total:0,items:[]};
 if(p==='/insights/summary')return{total:2,validated:1,invalidated:0,observing:1,reverted:0,pending:0,hit_rate:100,avg_gap:0,type_distribution:{}};
 if(p==='/review/dates'||p==='/review/done')return{dates:[]};
 if(p==='/review')return{date:day(0).slice(0,10),mode:'MOCK',data_source:'none',summary:{total_evals:0,signal_counts:{},total_trades:0,buy_count:0,sell_count:0,total_pnl:0,total_commission:0,total_tax:0,net_profit:0,price_open:0,price_close:0,price_high:0,price_low:0,insight_count:0,tf_event_count:0},eval_timeline:[],trades:[],insights:[],tf_events:[],strategy_params:[]};
 if(p==='/sector/stocks')return sector; if(p==='/sector/prices')return{cached:false,prices:Object.fromEntries(S.map(s=>[s.ticker,price(s.ticker)]))};
 if(p==='/sector/candles/batch')return Object.fromEntries(S.map(s=>[s.ticker,candles(s.ticker,+q.get('limit')||200,steps[q.get('timeframe')]||864e5)]));
 if(p==='/sector/signals')return{ma_proximity:[],support_strength:[]};
 if(p==='/settings')return{settings:{}};
 if(['/api-logs','/logs','/positions','/backtests'].includes(p))return[];
}
const server=http.createServer((req,res)=>{const u=new URL(req.url,'http://x');const b=req.method==='GET'?get(u.pathname.replace('/api/v1',''),u.searchParams):undefined;
 res.writeHead(b===undefined?404:200,{'content-type':'application/json'});res.end(JSON.stringify(b??{detail:'demo: read only'}))});
const evals=[['HOLD','딥 미도달'],['HOLD','단기 반등 미확인'],['BUY','5분봉 MA5 위 반등'],['HOLD','목표가 미도달']];
function frame(o){const b=Buffer.from(JSON.stringify(o));const h=b.length<126?Buffer.from([129,b.length]):Buffer.from([129,126,b.length>>8,b.length&255]);return Buffer.concat([h,b])}
server.on('upgrade',(req,s)=>{s.on('error',()=>{});
 const k=createHash('sha1').update(req.headers['sec-websocket-key']+'258EAFA5-E914-47DA-95CA-C5AB0DC85B11').digest('base64');
 s.write('HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: '+k+'\r\n\r\n');
 let n=0;const timer=setInterval(()=>{const t=new Date().toISOString(),px=200000+Math.round(Math.sin(n/2)*600),e=evals[n%4];
  s.write(frame({event:'PRICE_TICK',data:{ticker:'000660',price:px,change:px-199000,change_pct:(px/199000-1)*100,volume:2345678+n*50}}));
  if(n<8){s.write(frame({event:'STRATEGY_EVAL',data:{timestamp:t,strategy:'예시 전략 1',ticker:'000660',signal:e[0],reason:'[예시] '+e[1],price:px,position_qty:1,pnl_pct:1.1,available_cash:6000000,volume_surge:false,mtf_summary:{daily_above_ma20:true,weekly_above_ma20:true,'60m_above_ma20':true,'5m_above_ma5':n%2===0,'1m_above_ma5':true},metadata:{}}}));
   if(e[0]==='BUY')s.write(frame({event:'SIGNAL',data:{type:'BUY',strategy:'예시 전략 1',reason:'[예시] '+e[1],ticker:'000660',price:px,timestamp:t}}))}
  n++},300);s.on('close',()=>clearInterval(timer));s.on('data',d=>{if((d[0]&15)===8)s.end()})});
server.listen(8000,'127.0.0.1',()=>console.log('demo server: http://127.0.0.1:8000'));
