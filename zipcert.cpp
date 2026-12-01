// Bounded-distance list decoding for a ZIP method-8 payload.
#include "deflate_tokens.hpp"
#include "literal_roots.hpp"
#include <zlib.h>
#include <chrono>
#include <cstring>
#include <limits>
#include <new>
#include <stdexcept>
#include <unordered_map>
#include <utility>

namespace zipcert {

struct Mask {
    int first=-1, second=-1;
    Mask add(int bit) const {
        return first < 0 ? Mask{bit,-1} : Mask{first,bit};
    }
};

struct Flip {
    uint8_t& byte;
    uint8_t value;
    Flip(std::vector<uint8_t>& raw, int bit)
        : byte(raw[bit/8]), value(uint8_t(1u << (bit%8))) { byte ^= value; }
    ~Flip() { byte ^= value; }
    Flip(const Flip&) = delete;
};

struct Stream {
    z_stream z{};
    Stream() {
        if (inflateInit2(&z, -15) != Z_OK) throw std::runtime_error("inflateInit2");
    }
    ~Stream() { inflateEnd(&z); }
    int run(uint8_t* input, int in_size, uint8_t* output, int out_size, int mode) {
        if (inflateReset(&z) != Z_OK) throw std::runtime_error("inflateReset");
        z.next_in=input; z.avail_in=uInt(in_size);
        z.next_out=output; z.avail_out=uInt(out_size);
        int ret=inflate(&z, mode);
        if (ret == Z_MEM_ERROR) throw std::bad_alloc();
        if (ret == Z_STREAM_ERROR || ret == Z_NEED_DICT) throw std::runtime_error("inflate");
        return ret;
    }
};

struct Deadline {};
struct Ambiguous {};

struct SingleSpectrum {
    std::vector<std::pair<int,uint32_t>> changed;
    uint32_t baseline_crc=0;
    const std::vector<uint8_t>* baseline=nullptr;
    void record(int bit,uint32_t syndrome,bool different) {
        if (different) changed.emplace_back(bit,syndrome);
    }
};

struct Solver {
    typedef std::chrono::steady_clock Clock;
    std::vector<uint8_t> raw, out, first_out;
    Stream decoder;
    const int bytes, bits, size;
    const uint32_t target;
    Bits input;
    double seconds;
    Clock::time_point start;
    int poll_count=0, found=0, fixed_flag_bit=-1;
    Mask masks[2];
    uint64_t* stats;
    SingleSpectrum* spectrum=nullptr;

    Solver(const uint8_t* data, int n, int s, uint32_t crc, double budget, uint64_t* counts)
        : raw(size_t(n)+4), out(size_t(s)+1), bytes(n), bits(8*n), size(s), target(crc),
          input{raw.data(),bits}, seconds(budget), start(Clock::now()), stats(counts) {
        std::memcpy(raw.data(),data,n);
    }

    void check_time() {
        if (std::chrono::duration<double>(Clock::now()-start).count() >= seconds)
            throw Deadline{};
    }
    void poll() {
        if (++poll_count == 256) { poll_count=0; check_time(); }
    }
    void save(Mask mask) {
        if (fixed_flag_bit>=0) {
            if (mask.first>=0 && mask.first<3) return;
            mask={fixed_flag_bit,mask.first};
        }
        if (found && std::equal(first_out.begin(),first_out.end(),out.begin())) return;
        masks[found++] = mask;
        if (found == 2) throw Ambiguous{};
        first_out.assign(out.begin(),out.begin()+size);
    }

    bool extended_header_error(int ret) const {
        return ret==Z_DATA_ERROR && decoder.z.msg &&
               std::strcmp(decoder.z.msg,"too many length or distance symbols")==0;
    }

    void consider(Mask mask) {
        uint32_t value=uint32_t(crc32(0,out.data(),size));
        if (spectrum) {
            if (mask.first>=0) spectrum->record(mask.first,value^spectrum->baseline_crc,
                !std::equal(spectrum->baseline->begin(),spectrum->baseline->end(),out.begin()));
        } else if (value==target) save(mask);
    }

    // RFC 1951 3.2.7 permits 31 or 32 declared distance code lengths.
    // Stock zlib rejects those headers even when no reserved symbol is used.
    // Here all block types are supported, including a later exceptional header.
    int extended_verify(Mask mask) {
        int p=0,written=0;
        while (p<bits) {
            poll();
            const int flags=input.take(p,3);
            if (flags<0 || (flags>>1)==3) break;
            if ((flags>>1)==0) {
                p=(p+7)&~7;
                int n=input.take(p,16), inv=input.take(p,16);
                if (n<0 || inv!=(65535-n) || n>size-written) break;
                if (n>(bits-p)/8) return bits;
                std::memcpy(out.data()+written,raw.data()+p/8,n);
                p+=8*n; written+=n;
            } else {
                Tables table;
                if (!table.load(input,(flags>>1)==1,p)) break;
                while (true) {
                    Token t=read(table,p); p=t.end;
                    if (t.count==0) break;
                    if (t.count<0 || t.count>size-written || (t.count>1 && t.value>written))
                        return (p+7)&~7;
                    if (t.count==1) out[written++]=uint8_t(t.value);
                    else for (int k=0;k<t.count;++k) { out[written]=out[written-t.value]; ++written; }
                }
            }
            if (flags&1) {
                if ((p+7)/8==bytes && written==size) consider(mask);
                break;
            }
        }
        return (p+7)&~7;
    }

    // With a frontier request, replay a short prefix *in isolation*. Later
    // bytes cannot repair a fatal error/overrun or a final block already seen.
    int verify(Mask mask, bool frontier=false) {
        poll(); ++stats[0];
        if (bytes>65536 || size>65536) check_time();
        int ret=decoder.run(raw.data(),bytes,out.data(),size+1,Z_FINISH);
        if (extended_header_error(ret)) return extended_verify(mask);
        if (ret == Z_STREAM_END && decoder.z.avail_in == 0 &&
            int(decoder.z.total_out) == size) consider(mask);
        if (frontier && decoder.z.avail_in > 0) {
            int prefix=int(decoder.z.total_in);
            ++stats[5];
            ret=decoder.run(raw.data(),prefix,out.data(),size+1,Z_FINISH);
            if (ret == Z_DATA_ERROR || ret == Z_STREAM_END || int(decoder.z.total_out)>size)
                return 8*prefix;
        }
        return bits;
    }
    void generic(int begin, int left, Mask mask, bool prune) {
        int end=verify(mask, prune && left);
        if (left) for (int bit=begin; bit<end; ++bit) {
            Flip change(raw,bit);
            generic(bit+1,left-1,mask.add(bit),prune);
        }
    }
    Token read(const Tables& tables,int p) {
        poll(); ++stats[3];
        return tables.read(input,p);
    }
    bool at_end(const Token& t) const { return t.count == 0 && t.end > bits-8; }

    void stored(Mask mask, int left) {
        if (bytes < 5 || size != bytes-5 || size>65535) return;
        const uint32_t wanted = uint32_t(size) | (uint32_t(65535-size)<<16);
        std::vector<int> mandatory;
        for (int j=0;j<32;++j) {
            if (((raw[1+j/8]>>(j%8))&1) != ((wanted>>j)&1)) mandatory.push_back(8+j);
        }
        if (int(mandatory.size())>left) return;
        for (int bit:mandatory) {
            raw[bit/8] ^= uint8_t(1u<<(bit%8)); mask=mask.add(bit); --left;
        }
        // On deadline/ambiguity the entire search unwinds, so no sibling reads raw.
        verify(mask);
        if (left) {
            uint32_t diff=uint32_t(crc32(0,raw.data()+5,size))^target;
            auto weights=last_weights();
            std::unordered_map<uint32_t,std::vector<int>> previous;
            for (int i=size-1;i>=0;--i) {
                poll();
                for (int j=0;j<8;++j) {
                    int bit=(5+i)*8+j;
                    uint32_t w=weights[j];
                    if (w==diff) { Flip f(raw,bit); verify(mask.add(bit)); }
                    if (left==2) {
                        auto match=previous.find(diff^w);
                        if (match!=previous.end()) for (int other:match->second) {
                            Flip f(raw,bit),g(raw,other); ++stats[6];
                            verify(mask.add(bit).add(other));
                        }
                        previous[w].push_back(bit);
                    }
                }
                advance(weights);
            }
        }
        for (int bit:mandatory) raw[bit/8] ^= uint8_t(1u<<(bit%8));
    }

    using Weights=std::array<uint32_t,8>;
    static Weights last_weights() {
        Weights w; uint8_t zero=0;
        for (int j=0;j<8;++j) {
            uint8_t b=uint8_t(1<<j);
            w[j]=uint32_t(crc32(0,&b,1)^crc32(0,&zero,1));
        }
        return w;
    }
    static void advance(Weights& w) {
        const auto* table=get_crc_table();
        for (auto& x:w) x=uint32_t(table[x&255])^(x>>8);
    }

    void final_body(const Tables&, int, Mask, int);
    bool single_edit(const LiteralRoots* cross=nullptr);

    // All earlier header changes have already been applied, in increasing
    // order. One untouched-header branch plus one branch per next header edit.
    void dynamic(int begin, int left, Mask mask) {
        poll(); ++stats[1];
        int ret=decoder.run(raw.data(),bytes,out.data(),1,Z_TREES);
        const bool valid=ret==Z_OK && (decoder.z.data_type&256);
        const bool extended=extended_header_error(ret);
        int cut=bits;
        if (extended) {
            Tables tables; int pos=3;
            bool parsed=tables.load(input,false,pos);
            cut=pos;
            if (cut<begin) { generic(begin,left,mask,true); return; }
            if (parsed) final_body(tables,cut,mask,left);
        } else if (valid) {
            cut=8*int(decoder.z.total_in)-(decoder.z.data_type&63);
            if (cut < begin || cut>bits) { generic(begin,left,mask,true); return; }
        } else if (ret==Z_DATA_ERROR && decoder.z.avail_in) {
            int prefix=int(decoder.z.total_in);
            if (decoder.run(raw.data(),prefix,out.data(),1,Z_TREES)==Z_DATA_ERROR)
                cut=prefix*8;
        }
        if (valid) {
            Tables tables; int pos=3;
            if (tables.load(input,false,pos) && pos==cut) final_body(tables,cut,mask,left);
            else generic(cut,left,mask,true);
        } else if (ret!=Z_DATA_ERROR) {
            generic(begin,left,mask,true); return;
        }
        for (int bit=begin;bit<cut;++bit) {
            Flip f(raw,bit);
            if (left==1) verify(mask.add(bit));
            else dynamic(bit+1,left-1,mask.add(bit));
        }
    }

    // On a parseable received stream, distinct literal roots can be changed
    // independently. Hits are replayed; an empty index proves nothing.
    void literal_witnesses(int radius) {
        check_time();
        int ret = decoder.run(raw.data(),bytes,out.data(),size+1,Z_FINISH);
        if (ret != Z_STREAM_END || decoder.z.avail_in || int(decoder.z.total_out)!=size) return;
        const uint32_t diff = uint32_t(crc32(0,out.data(),size)) ^ target;
        if (!diff) save({});
        LiteralRoots trace;
        if (!trace.build(input,size,[&] { poll(); })) return;
        std::unordered_multimap<uint32_t,int> previous;
        for (int i=0; i<int(trace.edits.size()); ++i) {
            poll();
            const auto& e = trace.edits[i];
            if (e.syndrome == diff) { Flip change(raw,e.bit); verify({e.bit,-1}); }
            if (radius < 2) continue;
            auto hits = previous.equal_range(diff ^ e.syndrome);
            for (auto it=hits.first; it!=hits.second; ++it) {
                poll();
                const auto& earlier = trace.edits[it->second];
                if (earlier.root == e.root) continue;
                Flip a(raw,earlier.bit), b(raw,e.bit);
                verify({earlier.bit,e.bit});
            }
            previous.emplace(e.syndrome,i);
        }
        if (radius==2 && !(raw[0]&1) && seconds>=1.0) {
            SingleSpectrum all;
            spectrum=&all;
            bool valid=single_edit(&trace);
            spectrum=nullptr;
            if (!valid) return;
            previous.clear();
            for (auto [bit,s]:all.changed) {
                poll();
                auto matches=previous.equal_range(diff ^ s);
                for (auto it=matches.first;it!=matches.second;++it) {
                    Flip a(raw,it->second), b(raw,bit);
                    verify({it->second,bit});
                }
                previous.emplace(s,bit);
            }
        }
    }

    void fast(int radius) {
        if (!bytes || !radius) { verify({}); return; }
#ifndef ZIPCERT_DISABLE_SINGLE_TRACE
        if (radius==1 && bytes<=640*1024 && size<=4*1024*1024) {
            single_edit(); return;
        }
#endif
#ifndef ZIPCERT_DISABLE_LITERAL_PROBE
        if ((!(raw[0]&1) || bytes>=4096) && bytes<=640*1024 && size<=4*1024*1024)
            literal_witnesses(radius);
#endif
        // Enumerate the three flag bits independently. Padding in a stored
        // header is ignored. Header values 6 and 7 are reserved.
        const int original=raw[0]&7;
        for (int cost=0;cost<=radius;++cost) for (int type=0;type<6;++type) {
            int delta=type^original, used=(delta&1)+((delta>>1)&1)+((delta>>2)&1);
            if (used!=cost) continue;
            raw[0]^=uint8_t(delta);
            Mask mask;
            for (int b=0;b<3;++b) if (delta&(1<<b)) mask=mask.add(b);
            const int left=radius-cost;
            if (!left) verify(mask);
            else if (!(type&1) && left==1 && mask.first>=0 &&
                     bytes<=640*1024 && size<=4*1024*1024) {
                fixed_flag_bit=mask.first;
                literal_witnesses(1);
                single_edit();
                fixed_flag_bit=-1;
            }
            else if (!(type&1)) generic(3,left,mask,true);
            else if (type==1) stored(mask,left);
            else if (type==3) {
                Tables fixed; int pos=3;
                if (!fixed.load(input,true,pos)) throw std::runtime_error("fixed table");
                final_body(fixed,3,mask,left);
            } else dynamic(3,left,mask);
            raw[0]^=uint8_t(delta);
        }
    }
};

#include "layout_crc.inc"
#include "single_edit.inc"

struct FirstEdit { int node, bit; int64_t key; bool same_layout; };

// Normal token edges point strictly forward. Enable each edge once every
// query with this much available history can traverse it. Path compression
// then returns the first token whose original distance would be impossible.
struct ReachablePrefix {
    std::vector<int> next;
    explicit ReachablePrefix(int n) : next(n) {
        for (int i=0;i<n;++i) next[i]=i;
    }
    int end(int node) {
        int root=node;
        while (next[root]!=root) root=next[root];
        while (next[node]!=node) { int prev=node; node=next[node]; next[prev]=root; }
        return root;
    }
};

void Solver::final_body(const Tables& tables, int begin, Mask mask, int left) {
    // Avoid indexing arbitrarily large files in RAM. The general engine has
    // the same coverage, and the deadline still yields an honest status.
    if (bits>1024*1024) { generic(begin,left,mask,true); return; }
    ++stats[2];
    verify(mask);
    std::vector<int> parent(left==2 ? bits+1 : 0, -1);
    std::vector<int64_t> height(bits+1);
    std::vector<int> need(bits+1);
    std::vector<uint8_t> good(bits+1);
    for (int p=bits-1;p>=begin;--p) {
        Token t=read(tables,p);
        if (t.count>0) {
            if (left==2) parent[p]=t.end;
            height[p]=t.count+height[t.end];
            good[p]=good[t.end];
            need[p]=std::max(t.count==1 ? 0 : t.value,need[t.end]-t.count);
        } else if (at_end(t)) good[p]=1;
    }
    // If this is the final token edit, the required output length fixes the
    // exact history length at its start and at its end.
    auto tail_length=[&](const Token& t)->int64_t {
        if (t.count<=0) return at_end(t) ? 0 : -1;
        if (!good[t.end] || need[t.end]>size-height[t.end]) return -1;
        int64_t len=t.count+height[t.end];
        if (t.count>1 && t.value>size-len) return -1;
        return len;
    };
    const bool expected_layout=good[begin] && height[begin]==size;
    bool group=left==2 && (!expected_layout || (need[begin]==0 && size<=512*1024));
    BaseLayout layout;
    if (group && expected_layout) group=layout.init(*this,tables,begin);
    std::vector<FirstEdit> queries;
    int64_t prefix=0;
    for (int p=begin;p<bits;) {
        Token t=read(tables,p);
        for (int i=p;i<t.end;++i) {
            Flip first(raw,i);
            Token a=read(tables,p);
            int64_t length=tail_length(a);
            if (length>=0 && prefix+length==size) {
                ++stats[4]; verify(mask.add(i));
            }
            if (left==1) continue;
            int region=-1;
            if (group && expected_layout)
                region=layout.add(*this,tables,p,i,int(prefix),a);
            if (a.count>0 && prefix+a.count<=size && (a.count==1 || a.value<=prefix)) {
                int node=a.end;
                int64_t produced=prefix+a.count;
                // Inside the repaired region the token boundaries can be
                // different. Cover all second-token edits there explicitly.
                if (region>=0) {
                    const int join=layout.edits[region].join;
                    while (node<join) {
                        Token inner=read(tables,node);
                        for (int j=node;j<inner.end;++j) {
                            Flip second(raw,j);
                            int64_t len=tail_length(read(tables,node));
                            if (len>=0 && produced+len==size) {
                                ++stats[4]; verify(mask.add(i).add(j));
                            }
                        }
                        if (at_end(inner)) { node=bits; break; }
                        if (inner.count<=0) throw std::runtime_error("region path mismatch");
                        produced+=inner.count; node=inner.end;
                    }
                    if (node!=join) throw std::runtime_error("region rejoin mismatch");
                }
                bool skip_pair=region>=0 || (group && !expected_layout &&
                               t.count>0 && t.count==a.count && t.end==a.end);
                if (node<bits) queries.push_back({node,i,size-produced-height[node],skip_pair});
            }
            // The second flip can be inside the *changed* token, even when
            // the one-flip token is invalid or its width has changed.
            for (int j=i+1;j<a.end;++j) {
                Flip second(raw,j);
                int64_t len=tail_length(read(tables,p));
                if (len>=0 && prefix+len==size) {
                    ++stats[4]; verify(mask.add(i).add(j));
                }
            }
        }
        if (t.count<=0 || prefix+t.count>size || (t.count>1 && t.value>prefix)) break;
        prefix+=t.count; p=t.end;
    }
    if (left==1) return;
    if (group && expected_layout) layout_pairs(*this,layout);
    if (queries.empty()) return;

    // Edges point to increasing bit offsets. Only index ancestors of a
    // possible first edit. Euler intervals answer "is the second token on
    // this first edit's unchanged continuation?" without scanning that path.
    std::vector<uint8_t> required(bits+1);
    for (const auto& q:queries) required[q.node]=1;
    std::vector<int> child(bits+1,-1), sibling(bits+1,-1);
    for (int p=begin;p<=bits;++p) if (required[p] && parent[p]>=0) {
        int up=parent[p];
        required[up]=1;
        sibling[p]=child[up]; child[up]=p;
    }
    std::vector<int> enter(bits+1),leave(bits+1),stack;
    int clock=0;
    for (int root=begin;root<=bits;++root) if (required[root] && parent[root]<0) {
        stack.push_back(root);
        while (!stack.empty()) {
            poll();
            int p=stack.back(); stack.pop_back();
            if (p<0) { leave[~p]=clock; continue; }
            enter[p]=clock++;
            stack.push_back(~p);
            for (int c=child[p];c>=0;c=sibling[c]) stack.push_back(c);
        }
    }
    // Between two edits, available history at p is size-key-height[p].
    // A later offset beyond the first impossible copy cannot fix that copy.
    ReachablePrefix walk(bits+1);
    std::vector<std::pair<int64_t,int>> thresholds;
    for (int p=begin;p<bits;++p) if (required[p] && parent[p]>=0) {
        Token t=read(tables,p);
        if (t.count==1) walk.next[p]=walk.end(parent[p]);
        else thresholds.emplace_back(height[p]+t.value,p);
    }
    std::sort(thresholds.begin(),thresholds.end());
    std::sort(queries.begin(),queries.end(),[](const FirstEdit& a,const FirstEdit& b){
        return a.key>b.key;
    });
    using Bucket=std::vector<std::array<int,3>>; // DFS entry, first bit, last reachable offset
    std::unordered_map<int64_t,Bucket> index[2];
    size_t enabled=0;
    for (const auto& q:queries) {
        while (enabled<thresholds.size() && thresholds[enabled].first<=size-q.key) {
            int p=thresholds[enabled++].second;
            walk.next[p]=walk.end(parent[p]);
        }
        index[int(q.same_layout)][q.key].push_back({enter[q.node],q.bit,walk.end(q.node)});
    }
    for (auto& group:index) for (auto& row:group)
        std::sort(row.second.begin(),row.second.end());
    for (int p=begin;p<bits;++p) if (required[p]) {
        Token t=read(tables,p);
        for (int j=p;j<t.end;++j) {
            Flip second(raw,j);
            Token b=read(tables,p);
            int64_t len=tail_length(b);
            if (len<0) continue;
            const bool skip_pair=group && (expected_layout ? layout.by_bit[j]>=0 &&
                                  layout.edits[layout.by_bit[j]].begin==p :
                                  t.count>0 && t.count==b.count && t.end==b.end);
            const int groups=skip_pair ? 1 : 2;
            for (int group=0;group<groups;++group) {
                auto hit=index[group].find(len-height[p]);
                if (hit==index[group].end()) continue;
                const Bucket& row=hit->second;
                auto it=std::lower_bound(row.begin(),row.end(),std::array<int,3>{enter[p],-1,-1});
                for (;it!=row.end() && (*it)[0]<leave[p];++it) {
                    if (p>(*it)[2]) { ++stats[11]; poll(); continue; }
                    int bit=(*it)[1];
                    Flip first(raw,bit); ++stats[4];
                    verify(mask.add(bit).add(j));
                }
            }
        }
    }
}

} // namespace zipcert

#ifdef _WIN32
#define ZIPCERT_EXPORT __declspec(dllexport)
#else
#define ZIPCERT_EXPORT
#endif

extern "C" ZIPCERT_EXPORT int certify_payload(const uint8_t* raw,int bytes,int size,uint32_t crc,
                    int radius,double seconds,int brute,int* witnesses,uint64_t* stats) {
    using namespace zipcert;
    if (bytes<0 || bytes>64*1024*1024 || size<0 || size>64*1024*1024 ||
        radius<0 || radius>2 || !(seconds>=0)) return -1;
    std::fill(stats,stats+12,0);
    std::fill(witnesses,witnesses+5,-1); witnesses[0]=0;
    try {
        Solver s(raw,bytes,size,crc,seconds,stats);
        bool exhausted=true;
        try {
            s.check_time();
            if (brute) s.generic(0,radius,{},false); else s.fast(radius);
        } catch (const Deadline&) { exhausted=false; }
          catch (const std::bad_alloc&) { exhausted=false; }
          catch (const Ambiguous&) { exhausted=false; }
        witnesses[0]=s.found;
        for (int i=0;i<s.found;++i) {
            witnesses[1+2*i]=s.masks[i].first;
            witnesses[2+2*i]=s.masks[i].second;
        }
        if (s.found==2) return 2;
        return exhausted ? s.found : 3;
    } catch (const std::bad_alloc&) { return 3; }
      catch (...) { return -2; }
}
