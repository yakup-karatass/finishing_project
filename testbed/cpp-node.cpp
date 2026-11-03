#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <map>
#include <netdb.h>
#include <numeric>
#include <poll.h>
#include <sstream>
#include <string>
#include <sys/resource.h>
#include <sys/socket.h>
#include <unistd.h>
#include <unordered_map>
#include <unordered_set>
#include <vector>
using namespace std;
using Clock=chrono::steady_clock;
static string envs(const char*k,const string&d){const char*v=getenv(k);return v?v:d;}
static int envi(const char*k,int d){return stoi(envs(k,to_string(d)));}
static double envd(const char*k,double d){return stod(envs(k,to_string(d)));}
static vector<string> split(const string&s,char c='|'){vector<string>v;stringstream ss(s);string x;while(getline(ss,x,c))v.push_back(x);return v;}
static vector<int> pathparse(const string&s){vector<int>v;for(auto&x:split(s,','))if(!x.empty())v.push_back(stoi(x));return v;}
static string pathstr(const vector<int>&p){ostringstream o;for(size_t i=0;i<p.size();++i){if(i)o<<',';o<<p[i];}return o.str();}
static string num(double x,int p=6){ostringstream o;o<<fixed<<setprecision(p)<<x;return o.str();}
struct Beta{double a=1,b=1;int obs=0;};
struct Neighbor{int sent=0,ok=0,samples=0,consistencyN=0;double out=1,reverse=1,prr=1,rtt=0,queue=0,consistency=.5,x=0,y=0;int64_t last=0;};
struct InLink{int last=0,received=0,expected=0;double prr=1;};
struct Pending{int next;Clock::time_point deadline;};
struct Counters{long long controlTx=0,controlRx=0,dataTx=0,dataRx=0,generated=0,acked=0,delivered=0,hops=0,duplicates=0;vector<double>delays;};
struct FuzzyStats{double risk=0,suit=0;long long n=0;};
static const map<string,array<double,4>> inputSets={{"low",{0,0,.25,.5}},{"medium",{.25,.45,.55,.75}},{"high",{.5,.75,1,1}}};
static const map<string,array<double,4>> riskSets={{"low",{0,0,.18,.4}},{"medium",{.25,.42,.58,.75}},{"high",{.6,.82,1,1}}};
static const map<string,array<double,4>> suitSets={{"poor",{0,0,.2,.42}},{"fair",{.28,.45,.58,.76}},{"good",{.6,.8,1,1}}};
using Ante=vector<pair<string,string>>;using Rule=pair<Ante,string>;
static const vector<Rule> secRules={
 {{{"trust","low"},{"confidence","high"}},"high"},{{{"consistency","low"},{"confidence","medium"}},"high"},
 {{{"trust","medium"},{"confidence","high"}},"medium"},{{{"consistency","medium"},{"confidence","high"}},"medium"},
 {{{"link","low"},{"confidence","high"}},"medium"},{{{"trust","high"},{"consistency","high"},{"link","high"},{"confidence","medium"}},"low"},
 {{{"trust","high"},{"consistency","high"},{"link","high"},{"confidence","high"}},"low"},{{{"confidence","low"}},"medium"}};
static const vector<Rule> netRules={
 {{{"link","low"}},"poor"},{{{"queue","high"}},"poor"},{{{"progress","low"}},"poor"},
 {{{"link","high"},{"queue","low"},{"progress","high"}},"good"},{{{"link","high"},{"queue","medium"},{"progress","high"}},"good"},
 {{{"link","medium"},{"queue","low"},{"progress","high"}},"fair"},{{{"link","medium"},{"progress","medium"}},"fair"},
 {{{"link","high"},{"progress","medium"}},"fair"},{{{"queue","medium"},{"progress","low"}},"poor"}};
static double clamp01(double x){return max(0.0,min(1.0,x));}
static double trap(double x,const array<double,4>&p){auto[a,b,c,d]=p;if(x<a||x>d)return 0;if(x>=b&&x<=c)return 1;if(x<b)return b==a?1:(x-a)/(b-a);return d==c?1:(d-x)/(d-c);}
static double infer(const map<string,double>&in,const vector<Rule>&rules,const map<string,array<double,4>>&outs){double area=0,moment=0;
 for(int i=0;i<=1000;i++){double x=i/1000.0,agg=0;for(const auto&rule:rules){double strength=1;for(const auto&[key,label]:rule.first)strength=min(strength,trap(clamp01(in.at(key)),inputSets.at(label)));agg=max(agg,min(strength,trap(x,outs.at(rule.second))));}area+=agg;moment+=agg*x;}return area?moment/area:.5;}
static double security(double trust,double consistency,double confidence,double link){return infer({{"trust",trust},{"consistency",consistency},{"confidence",confidence},{"link",link}},secRules,riskSets);}
static double network(double link,double queue,double progress){return infer({{"link",link},{"queue",queue},{"progress",progress}},netRules,suitSets);}
int main(int argc,char**argv){
 if(argc>1&&string(argv[1])=="--fuzzy-self-test"){cout<<"{\"security\":"<<num(security(.95,.95,.9,.95))<<",\"network\":"<<num(network(.95,.05,.9))<<",\"weakSecurity\":"<<num(security(.2,.2,.9,.2))<<",\"weakNetwork\":"<<num(network(.2,.9,.1))<<"}"<<endl;return 0;}
 const int id=envi("NODE_ID",1),count=envi("NODE_COUNT",5),port=envi("PORT",4401),duration=envi("RUN_SECONDS",20);const double rate=envd("RATE_PPS",5),x=envd("X",0),y=envd("Y",0);const string run=envs("RUN_ID","cpp");
 vector<int>links;for(const auto&s:split(envs("LINKS",""),','))if(!s.empty())links.push_back(stoi(s));const string out="/data/"+run+"-node-"+to_string(id)+".jsonl";
 int fd=socket(AF_INET,SOCK_DGRAM,0);if(fd<0){perror("socket");return 2;}sockaddr_in local{};local.sin_family=AF_INET;local.sin_addr.s_addr=INADDR_ANY;local.sin_port=htons(port);if(bind(fd,reinterpret_cast<sockaddr*>(&local),sizeof(local))<0){perror("bind");return 2;}
 map<int,sockaddr_in>destinations;for(int n:links){addrinfo hints{};hints.ai_family=AF_INET;hints.ai_socktype=SOCK_DGRAM;addrinfo*res=nullptr;string host="node"+to_string(n);int rc=getaddrinfo(host.c_str(),to_string(port).c_str(),&hints,&res);if(rc==0&&res){destinations[n]=*reinterpret_cast<sockaddr_in*>(res->ai_addr);freeaddrinfo(res);}}
 map<int,Neighbor>neighbors;map<int,InLink>incoming;map<int,Beta>trust;map<string,int64_t>seen;map<int,Pending>pending;vector<vector<int>>routes;Counters c;FuzzyStats fs;
 auto nowms=[](){return chrono::duration_cast<chrono::milliseconds>(chrono::system_clock::now().time_since_epoch()).count();};
 auto log=[&](const string&e){ofstream f(out,ios::app);f<<"{\"time\":"<<nowms()<<",\"node\":"<<id<<",\"event\":"<<e<<"}\n";};
 auto sendtoNode=[&](int n,const string&msg,bool control){auto it=destinations.find(n);if(it==destinations.end())return;ssize_t sent=sendto(fd,msg.data(),msg.size(),0,reinterpret_cast<sockaddr*>(&it->second),sizeof(sockaddr_in));if(sent>0){if(control)c.controlTx+=sent;else c.dataTx+=sent;}};
 auto updateTrust=[&](int n,bool ok){auto&t=trust[n];if(ok)t.a++;else t.b++;t.obs++;};
 auto touch=[&](const string&k,int64_t ttl=60000){auto t=nowms();auto it=seen.find(k);if(it!=seen.end()&&it->second>t)return false;seen[k]=t+ttl;return true;};
 auto fuzzyScore=[&](int n,int dest)->double{auto qi=neighbors.find(n);if(qi==neighbors.end()||nowms()-qi->second.last>1500)return -1;const Neighbor&q=qi->second;const Beta&t=trust[n];
   const vector<int>*route=nullptr;for(const auto&r:routes)if(r.size()>1&&r[0]==id&&r[1]==n&&r.back()==dest){route=&r;break;}if(!route)return -1;
   double progress=clamp01(1.0-(static_cast<double>(route->size())-2)/max(1,count-1));double conf=(t.obs+q.consistencyN+q.samples)/static_cast<double>(t.obs+q.consistencyN+q.samples+5);double prr=q.prr;
   double link=.7*prr+.3*(1-min(1.0,q.rtt/1000.0));double risk=security(t.a/(t.a+t.b),q.consistency,conf,link);double etx=1/max(.01,prr);double suit=network(1/etx,q.queue,progress);fs.risk+=risk;fs.suit+=suit;fs.n++;return suit*(1-risk);};
 auto choose=[&](const vector<int>&path,int dest)->int{int best=-1;double bests=-1;for(const auto&r:routes){if(r.size()<2||r[0]!=id||r.back()!=dest)continue;int n=r[1];if(find(path.begin(),path.end(),n)!=path.end()||find(links.begin(),links.end(),n)==links.end())continue;double s=fuzzyScore(n,dest);if(s>bests){best=n;bests=s;}}return best;};
 auto trackPending=[&](int n,int s){pending[s]={n,Clock::now()+chrono::milliseconds(700)};};
 auto handle=[&](const string&raw){auto a=split(raw);if(a.empty())return;const string k=a[0];if(k=="H"||k=="A"||k=="Q"||k=="R"||k=="K")c.controlRx+=raw.size();
   try{
    if(k=="H"){int n=stoi(a[1]),s=stoi(a[2]);double claim=stod(a[4]);auto&l=incoming[n];if(l.last==0){l.last=s;l.prr=1;}else{int gap=max(1,s-l.last);l.expected+=gap;l.received++;l.last=s;l.prr=l.received/static_cast<double>(max(1,l.expected));}double consistency=isfinite(claim)?max(0.0,1-abs(claim-l.prr)):.5;double q=min(1.0,pending.size()/8.0);sendtoNode(n,"A|"+to_string(id)+"|"+a[3]+"|"+num(q,5)+"|"+num(l.prr,5)+"|"+num(consistency,5)+"|"+num(x,2)+"|"+num(y,2),true);return;}
    if(k=="A"){int n=stoi(a[1]);auto&q=neighbors[n];q.ok++;q.reverse=q.ok/static_cast<double>(max(1,q.sent));q.prr=q.out*q.reverse;q.rtt=nowms()-stoll(a[2]);q.queue=.8*q.queue+.2*stod(a[3]);q.consistency=.8*q.consistency+.2*stod(a[5]);q.consistencyN++;q.samples++;q.last=nowms();q.x=stod(a[6]);q.y=stod(a[7]);return;}
    if(k=="Q"){int from=stoi(a[1]),origin=stoi(a[2]),dest=stoi(a[3]),s=stoi(a[4]);auto p=pathparse(a[5]);string key="r"+to_string(origin)+"-"+to_string(s);if(find(p.begin(),p.end(),id)!=p.end()||p.size()>static_cast<size_t>(count)||!touch(key))return;p.push_back(id);if(id==dest){if(p.size()>1)sendtoNode(p[p.size()-2],"R|"+to_string(origin)+"|"+to_string(dest)+"|"+to_string(s)+"|"+pathstr(p),true);}else for(int n:links)if(n!=from)sendtoNode(n,"Q|"+to_string(id)+"|"+to_string(origin)+"|"+to_string(dest)+"|"+to_string(s)+"|"+pathstr(p),true);return;}
    if(k=="R"){int origin=stoi(a[1]),dest=stoi(a[2]),s=stoi(a[3]);(void)origin;(void)dest;(void)s;auto p=pathparse(a[4]);auto it=find(p.begin(),p.end(),id);if(it==p.end())return;int i=distance(p.begin(),it);if(i+1<static_cast<int>(p.size())&&none_of(routes.begin(),routes.end(),[&](const auto&r){return r==p;}))routes.push_back(p);if(i>0)sendtoNode(p[i-1],raw,true);return;}
    if(k=="D"){int from=stoi(a[1]),origin=stoi(a[2]),dest=stoi(a[3]),s=stoi(a[4]);int64_t created=stoll(a[5]);auto p=pathparse(a[6]);c.dataRx+=raw.size();string key="d"+to_string(origin)+"-"+to_string(s);if(!touch(key)){c.duplicates++;return;}p.push_back(id);if(id==dest){c.delivered++;c.hops+=p.size()-1;c.delays.push_back(nowms()-created);if(p.size()>1)sendtoNode(p[p.size()-2],"K|"+to_string(origin)+"|"+to_string(dest)+"|"+to_string(s)+"|"+pathstr(p)+"|"+to_string(created),true);}else{int n=choose(p,dest);if(n>=0){trackPending(n,s);sendtoNode(n,"D|"+to_string(id)+"|"+to_string(origin)+"|"+to_string(dest)+"|"+to_string(s)+"|"+to_string(created)+"|"+pathstr(p)+"|64",false);}}(void)from;return;}
    if(k=="K"){int origin=stoi(a[1]),dest=stoi(a[2]),s=stoi(a[3]);(void)origin;(void)dest;auto p=pathparse(a[4]);auto it=find(p.begin(),p.end(),id);int i=it==p.end()?-1:distance(p.begin(),it);if(i>=0&&i+1<static_cast<int>(p.size())){int n=p[i+1];updateTrust(n,true);pending.erase(s);}if(id==1)c.acked++;else if(i>0)sendtoNode(p[i-1],raw,true);return;}
   }catch(const exception&){}
 };
 struct rusage usage0{};getrusage(RUSAGE_SELF,&usage0);auto t0=Clock::now(),end=t0+chrono::seconds(duration),nextHello=t0+chrono::milliseconds(100),nextDiscovery=t0+chrono::milliseconds(500),nextData=t0+chrono::seconds(1);int seq=0,hseq=0;
 log("{\"type\":\"started\",\"arch\":\"fuzzy_main\",\"lang\":\"cpp\",\"metrics\":\"M2\",\"fuzzy\":\"Mamdani-v1\"}");
 while(Clock::now()<end){pollfd pfd{fd,POLLIN,0};poll(&pfd,1,2);if(pfd.revents&POLLIN){char buf[4096];for(;;){ssize_t n=recvfrom(fd,buf,sizeof(buf),MSG_DONTWAIT,nullptr,nullptr);if(n<=0)break;handle(string(buf,static_cast<size_t>(n)));}}
   auto now=Clock::now();for(auto it=pending.begin();it!=pending.end();){if(now>=it->second.deadline){updateTrust(it->second.next,false);it=pending.erase(it);}else ++it;}
   if(now>=nextHello){nextHello=now+chrono::milliseconds(500);++hseq;for(int n:links){auto&q=neighbors[n];q.sent++;q.out=q.ok/static_cast<double>(max(1,q.sent-1));sendtoNode(n,"H|"+to_string(id)+"|"+to_string(hseq)+"|"+to_string(nowms())+"|"+num(q.out,5)+"|"+num(min(1.0,pending.size()/8.0),5),true);}}
   if(now>=nextDiscovery){nextDiscovery=now+chrono::seconds(5);++seq;routes.clear();for(auto it=seen.begin();it!=seen.end();)if(it->first.rfind("r",0)==0)it=seen.erase(it);else ++it;for(int n:links)sendtoNode(n,"Q|"+to_string(id)+"|"+to_string(id)+"|"+to_string(count)+"|"+to_string(seq)+"|"+to_string(id),true);log("{\"type\":\"discovery\",\"routes\":"+to_string(routes.size())+"}");}
   if(id==1&&now>=nextData){nextData=now+chrono::duration_cast<Clock::duration>(chrono::duration<double>(1/max(1.0,rate)));int n=choose({id},count);if(n>=0){++seq;++c.generated;int64_t created=nowms();trackPending(n,seq);sendtoNode(n,"D|"+to_string(id)+"|"+to_string(id)+"|"+to_string(count)+"|"+to_string(seq)+"|"+to_string(created)+"|"+to_string(id)+"|64",false);}}
 }
 struct rusage usage1{};getrusage(RUSAGE_SELF,&usage1);vector<double>ds=c.delays;sort(ds.begin(),ds.end());double mean=ds.empty()?0:accumulate(ds.begin(),ds.end(),0.0)/ds.size();double p95=ds.empty()?0:ds[min(ds.size()-1,static_cast<size_t>(floor(ds.size()*.95)))];
 long long rss=usage1.ru_maxrss;double cpu=(usage1.ru_utime.tv_sec-usage0.ru_utime.tv_sec)+(usage1.ru_stime.tv_sec-usage0.ru_stime.tv_sec)+(usage1.ru_utime.tv_usec-usage0.ru_utime.tv_usec+usage1.ru_stime.tv_usec-usage0.ru_stime.tv_usec)/1e6;
 string delays="[";for(size_t i=0;i<ds.size();++i){if(i)delays+=",";delays+=num(ds[i],0);}delays+="]";double pdr=id==1?c.acked/static_cast<double>(max(1LL,c.generated)):0;
 ostringstream sm;sm<<"{\"type\":\"summary\",\"arch\":\"fuzzy_main\",\"metrics\":\"M2\",\"node\":"<<id<<",\"durationSeconds\":"<<duration<<",\"controlTx\":"<<c.controlTx<<",\"controlRx\":"<<c.controlRx<<",\"dataTx\":"<<c.dataTx<<",\"dataRx\":"<<c.dataRx<<",\"generated\":"<<c.generated<<",\"ackReceived\":"<<c.acked<<",\"delivered\":"<<c.delivered<<",\"hops\":"<<c.hops<<",\"duplicates\":"<<c.duplicates<<",\"delays\":"<<delays<<",\"pdr\":"<<num(pdr)<<",\"meanDelayMs\":"<<(ds.empty()?"null":num(mean))<<",\"p95DelayMs\":"<<(ds.empty()?"null":num(p95))<<",\"fuzzyEvalCount\":"<<fs.n<<",\"meanSecurityRisk\":"<<(fs.n?num(fs.risk/fs.n):"null")<<",\"meanNetworkSuitability\":"<<(fs.n?num(fs.suit/fs.n):"null")<<",\"neighborRecords\":"<<neighbors.size()<<",\"rssKb\":"<<rss<<",\"cpuSeconds\":"<<num(cpu)<<"}";
 log(sm.str());cout<<sm.str()<<endl;close(fd);return 0;
}
