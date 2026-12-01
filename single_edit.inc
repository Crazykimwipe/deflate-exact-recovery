// Exact radius-one search from the received parse, including a usable prefix
// when that parse fails. Input changes are always undone by Solver::Flip.
struct SingleBlock {
    int start, output = 0, body = -1, stop = -1, stored = -1;
    bool final, fixed;
    Tables tables;
    std::vector<int> tokens;
    SingleBlock(int position,int flags) : start(position),final(flags&1),fixed((flags>>1)==1) {}
};

bool Solver::single_edit(const LiteralRoots* cross) {
    std::vector<uint8_t> plain;
    std::vector<int> parent, at(bits+1,-1);
    std::vector<SingleBlock> blocks;
    int pos=0;
    const int trace_limit=std::min(5*1024*1024,2*size+65536);
    bool complete=false, history_sensitive=false;
    while (pos<bits) {
        poll();
        int header=pos, flags=input.take(pos,3);
        if (flags<0 || (flags>>1)==3) break;
        blocks.emplace_back(header,flags);
        auto& b=blocks.back();
        b.output=int(plain.size());
        if ((flags>>1)==0) {
            pos=(pos+7)&~7;
            int n=input.take(pos,16), inv=input.take(pos,16);
            if (n<0 || inv!=65535-n || n>(bits-pos)/8) break;
            if (n>trace_limit-int(plain.size())) { history_sensitive=true; break; }
            b.body=pos; b.stored=n;
            at[pos]=int(plain.size());
            for (int i=0;i<n;++i) {
                poll();
                parent.push_back(-1); plain.push_back(raw[pos/8]); pos+=8;
            }
        } else {
            if (!b.tables.load(input,b.fixed,pos)) break;
            b.body=pos;
            bool ended=false;
            while (pos<bits) {
                poll();
                int begin=pos, written=int(plain.size());
                at[begin]=written; b.stop=begin;
                Token t=b.tables.read(input,pos); pos=t.end;
                if (t.count<0) break;
                if (t.count>trace_limit-written || (t.count>1 && t.value>written)) {
                    history_sensitive=true; break;
                }
                b.tokens.push_back(begin);
                if (!t.count) { ended=true; break; }
                if (t.count==1) { plain.push_back(uint8_t(t.value)); parent.push_back(-1); }
                else for (int j=0;j<t.count;++j) {
                    int from=written+j-t.value;
                    uint8_t x=plain[from]; plain.push_back(x); parent.push_back(from);
                }
            }
            if (!ended) break;
        }
        if (b.final) { complete=(pos+7)/8==bytes; break; }
    }
    // An unconsumed suffix cannot affect the first invalid token/header, an
    // output overrun, or an EOB which leaves complete trailing bytes.
    const int frontier=std::min(bits,(pos+7)&~7);
    const bool aligned=complete && int(plain.size())==size;
    if (spectrum && !aligned) return false;
    const int shift=size-int(plain.size());
    std::vector<uint8_t> shifted,legal_suffix;
    std::vector<int> shifted_parent;
    if (complete && !aligned) {
        shifted.resize(size); shifted_parent.assign(size,-1);
        legal_suffix.assign(plain.size()+1,1);
        for (int j=int(plain.size())-1;j>=0;--j) {
            poll();
            int k=j+shift, from=parent[j];
            legal_suffix[j]=legal_suffix[j+1] && (from<0 || from+shift>=0);
            if (k<0) continue;
            shifted[k]=plain[j];
            if (from>=0 && from+shift>=0) shifted_parent[k]=from+shift;
        }
    }
    const auto& reference=aligned ? plain : shifted;
    const auto& dependency=aligned ? parent : shifted_parent;
    std::vector<Weights> weight;
    std::vector<uint32_t> prefix;
    uint32_t wanted=0;
    if (complete) {
        uint32_t base_crc=uint32_t(crc32(0,reference.data(),size));
        wanted=target ^ base_crc;
        if (spectrum) { spectrum->baseline=&plain; spectrum->baseline_crc=base_crc; }
        weight.resize(size);
        auto col=last_weights();
        for (int j=size-1;j>=0;--j) {
            poll();
            for (int k=0;k<8;++k) {
                weight[j][k]^=col[k];
                if (dependency[j]>=0) weight[dependency[j]][k]^=weight[j][k];
            }
            advance(col);
        }
        if (!aligned) {
            int common=std::min(size,int(plain.size()));
            prefix.resize(common+1);
            for (int k=0;k<common;++k) {
                poll();
                unsigned d=plain[k]^reference[k];
                int from=dependency[k];
                if (from>=0) d^=plain[from]^reference[from];
                prefix[k+1]=prefix[k];
                for (int bit=0;d;++bit,d>>=1)
                    if (d&1) prefix[k+1]^=weight[k][bit];
            }
        }
    }
    verify({});
    std::vector<int> literal_root,first,last;
    if (cross) {
        literal_root.assign(size,-1);
        first.assign(cross->root_positions.size(),-1); last.resize(first.size());
        for (int r=0;r<int(first.size());++r) literal_root[cross->root_positions[r]]=r;
        for (int j=0;j<size;++j) { poll(); if (parent[j]>=0) literal_root[j]=literal_root[parent[j]]; }
        for (int i=0;i<int(cross->edits.size());++i) {
            int r=cross->edits[i].root;
            if (first[r]<0) first[r]=i;
            last[r]=i+1;
        }
    }
    auto result=[&](int bit,uint32_t syndrome,bool different) {
        if (spectrum) spectrum->record(bit,syndrome,different);
        else if (syndrome==wanted) verify({bit,-1});
    };
    auto region=[&](int bit,int origin,const uint8_t* data,int length) {
        uint32_t syndrome=aligned ? 0 : prefix[origin];
        bool different=false;
        for (int i=0;i<length;++i) {
            int j=origin+i;
            unsigned d=data[i]^reference[j];
            different|=d!=0;
            int from=dependency[j];
            if (from>=origin) d^=data[from-origin]^reference[from];
            else if (!aligned && from>=0) d^=plain[from]^reference[from];
            for (int k=0;d;++k,d>>=1)
                if (d&1) syndrome^=weight[j][k];
        }
        result(bit,syndrome,different);
        return syndrome;
    };
    std::unordered_map<int,int> block_starts;
    for (const auto& b:blocks) block_starts.emplace(b.start,b.output);
    Stream fragment;
    auto finish=[&](const SingleBlock& b,int bit) {
        if (b.output>size) return;
        // Restart raw inflate at the original block header with its exact
        // incoming window. Z_BLOCK exposes the bit position after the EOB.
        z_stream& z=fragment.z;
        int offset=b.start%8, in=(b.start+7)/8, history=std::min(b.output,32768);
        if (inflateReset(&z)!=Z_OK ||
            (history && inflateSetDictionary(&z,plain.data()+b.output-history,history)!=Z_OK) ||
            (offset && inflatePrime(&z,8-offset,raw[b.start/8]>>offset)!=Z_OK)) {
            verify({bit,-1}); return;
        }
        z.next_in=raw.data()+in; z.avail_in=bytes-in;
        z.next_out=out.data(); z.avail_out=size-b.output+1;
        while (true) {
            poll();
            int ret=inflate(&z,Z_BLOCK), produced=int(z.total_out);
            if (produced>size-b.output) return;
            if (ret==Z_DATA_ERROR) {
                if (z.msg && std::strcmp(z.msg,"too many length or distance symbols")==0)
                    verify({bit,-1});
                return;
            }
            if (ret!=Z_OK || !(z.data_type&128)) { verify({bit,-1}); return; }
            int end=8*(in+int(z.total_in))-(z.data_type&63);
            if (z.data_type&64) {
                if ((end+7)/8==bytes && produced==size-b.output) {
                    if (complete) region(bit,b.output,out.data(),produced);
                    else verify({bit,-1});
                }
                return;
            }
            auto next=block_starts.find(end);
            if (next!=block_starts.end()) {
                int shift=b.output+produced-next->second;
                if (complete) {
                    if (int64_t(plain.size())+shift==size &&
                        (aligned || legal_suffix[next->second]))
                        region(bit,b.output,out.data(),produced);
                    return;
                }
                if (!complete && (!shift || !history_sensitive)) return;
            }
        }
    };
    std::vector<uint8_t> local;
    auto token_edit=[&](const SingleBlock& b,int begin,int bit) {
        Flip f(raw,bit);
        const int origin=at[begin];
        if (origin>size) return;
        int q=begin, emitted=origin;
        local.clear();
        for (int steps=0;steps<96;++steps) {
            poll();
            Token t=b.tables.read(input,q); q=t.end;
            if (t.count<0 || t.count>size-emitted || (t.count>1 && t.value>emitted)) return;
            if (!t.count) {
                if (b.final && ((q+7)/8!=bytes || emitted!=size)) return;
                // The next header is now at q. These three syntax failures
                // are independent of all incoming history values.
                if (!b.final) {
                    int next=q, flag=input.take(next,3);
                    if (flag<0 || (flag>>1)==3) return;
                    if ((flag>>1)==0) {
                        next=(next+7)&~7;
                        int n=input.take(next,16), inv=input.take(next,16);
                        if (n<0 || inv!=65535-n || n>size-emitted || n>(bits-next)/8) return;
                    } else if ((flag>>1)==2) {
                        Tables table;
                        if (!table.load(input,false,next)) return;
                    }
                }
                finish(b,bit); return;
            }
            if (complete) {
                if (int(local.size())+t.count>4096) { finish(b,bit); return; }
                if (t.count==1) local.push_back(uint8_t(t.value));
                else for (int j=0;j<t.count;++j) {
                    int from=emitted+j-t.value;
                    uint8_t x=from<origin ? plain[from] : local[from-origin];
                    local.push_back(x);
                }
            }
            emitted+=t.count;
            if (q<=b.stop && at[q]>=0) {
                int shift=emitted-at[q];
                if (!complete) {
                    if (shift && history_sensitive) finish(b,bit);
                    return;
                }
                if (int64_t(plain.size())+shift!=size) return;
                if (!aligned && !legal_suffix[at[q]]) return;
                uint32_t single=region(bit,origin,local.data(),emitted-origin);
                if (cross && !steps && t.count>1 && b.output) {
                    Token old{};
                    // input still contains the changed bit. Temporarily
                    // restore it to read the baseline copy instruction.
                    { Flip undo(raw,bit); old=b.tables.read(input,begin); }
                    if (old.end==q && old.count==t.count && old.value!=t.value) {
                        std::unordered_map<int,Weights> effect;
                        for (int j=0;j<t.count;++j) {
                            int a=literal_root[origin-old.value+j%old.value];
                            int c=literal_root[origin-t.value+j%t.value];
                            if (a==c) continue;
                            for (int r:{a,c}) {
                                if (r<0 || cross->root_positions[r]>=b.output) continue;
                                auto& w=effect[r];
                                for (int k=0;k<8;++k) {
                                    w[k]^=weight[origin+j][k];
                                    if (j+old.value<t.count) w[k]^=weight[origin+j+old.value][k];
                                }
                            }
                        }
                        for (const auto& item:effect) {
                            for (int i=first[item.first];i<last[item.first];++i) {
                                const auto& e=cross->edits[i];
                                uint32_t interaction=0;
                                for (int k=0;k<8;++k) if (e.delta&(1<<k)) interaction^=item.second[k];
                                ++stats[8];
                                if (!interaction || (single^e.syndrome^interaction)!=wanted) continue;
                                ++stats[10];
                                auto* recording=spectrum; spectrum=nullptr;
                                { Flip first_change(raw,e.bit); verify({e.bit,bit}); }
                                spectrum=recording;
                            }
                        }
                    }
                }
                return;
            }
            if (q>b.stop) { finish(b,bit); return; }
        }
        finish(b,bit);
    };
    int cursor=0;
    for (const auto& b:blocks) {
        if (b.body<0) break;
        for (;cursor<b.body;++cursor) { poll(); Flip f(raw,cursor); finish(b,cursor); }
        if (b.stored>=0) {
            for (int j=0;j<b.stored;++j) for (int k=0;k<8;++k,++cursor) {
                poll();
                if (aligned) { Flip f(raw,cursor); result(cursor,weight[at[b.body]+j][k],true); }
            }
        } else for (int begin:b.tokens) {
            Token original=b.tables.read(input,begin);
            for (;cursor<original.end;++cursor) token_edit(b,begin,cursor);
        }
    }
    for (;cursor<frontier;++cursor) { Flip f(raw,cursor); verify({cursor,-1}); }
    return true;
}
