// Included inside namespace zipcert, after Solver. A local edit can change
// several token widths and copy operations before it rejoins the original
// parse at exactly the same bit offset AND output length.
struct LayoutEdit {
    int bit, begin, join, start;
    // Each emitted byte refers to an unchanged prefix index, or to a literal
    // constant encoded as -1-value. Overlapping copies are fully expanded
    // *inside the small region*, not through the rest of the file.
    std::vector<int> before, after;
    uint32_t syndrome=0;
};

struct BaseLayout {
    std::vector<int> position, parent, by_bit;
    std::vector<uint8_t> base;
    std::vector<LayoutEdit> edits;
    size_t symbols=0;

    bool init(Solver& s,const Tables& tables,int begin) {
        int ret=s.decoder.run(s.raw.data(),s.bytes,s.out.data(),s.size+1,Z_FINISH);
        if (ret!=Z_STREAM_END || s.decoder.z.avail_in || int(s.decoder.z.total_out)!=s.size) return false;
        base.assign(s.out.begin(),s.out.begin()+s.size);
        position.assign(s.bits+1,-1); by_bit.assign(s.bits,-1); parent.assign(s.size,-1);
        int written=0;
        for (int p=begin;p<s.bits;) {
            position[p]=written;
            Token t=s.read(tables,p);
            if (s.at_end(t) && written==s.size) { position[s.bits]=written; return true; }
            if (t.count<=0 || written+t.count>s.size || (t.count>1 && t.value>written)) return false;
            if (t.count>1) for (int j=written;j<written+t.count;++j) parent[j]=j-t.value;
            written+=t.count; p=t.end;
        }
        return false;
    }

    int add(Solver& s,const Tables& tables,int begin,int bit,int start,Token t) {
        // Unindexed edits are handled by the length-forest search.
        if (symbols>=2*1024*1024) return -1;
        LayoutEdit e{bit,begin,-1,start,{},{},0};
        int written=start;
        for (int tokens=0;tokens<24;++tokens) {
            if (s.at_end(t)) { if (written==s.size) e.join=s.bits; break; }
            if (t.count<=0 || written+t.count>s.size || written-start+t.count>512 ||
                (t.count>1 && t.value>written)) return -1;
            if (t.count==1) e.after.push_back(-1-t.value);
            else for (int j=0;j<t.count;++j) {
                int from=written+j-t.value;
                e.after.push_back(from<start ? from : e.after[from-start]);
            }
            written+=t.count;
            if (position[t.end]>=0) {
                if (position[t.end]==written && t.end<s.bits) e.join=t.end;
                break;
            }
            t=s.read(tables,t.end);
        }
        if (e.join<0) return -1;
        for (int j=start;j<written;++j) {
            int from=parent[j];
            e.before.push_back(from<0 ? -1-int(base[j]) : from<start ? from : e.before[from-start]);
        }
        symbols+=e.after.size();
        by_bit[bit]=int(edits.size());
        edits.push_back(std::move(e));
        return by_bit[bit];
    }
};

// Overwrite a region's bytes by a delta vector. Subtract the change already
// inherited from an original parent inside that region before injecting
// into the weighted copy forest.
static uint32_t effect(const LayoutEdit& e,const std::vector<int>& parent,
                       const std::vector<Solver::Weights>& weight,const uint8_t* change) {
    uint32_t result=0;
    for (int j=0;j<int(e.after.size());++j) {
        unsigned v=change[j];
        int pred=parent[e.start+j];
        if (pred>=e.start) v^=change[pred-e.start];
        for (int b=0;v;++b,v>>=1) if (v&1) result^=weight[e.start+j][b];
    }
    return result;
}

static void single_delta(const LayoutEdit& e,const std::vector<uint8_t>& base,uint8_t* dst) {
    for (int j=0;j<int(e.after.size());++j) {
        int source=e.after[j];
        dst[j]=base[e.start+j]^(source<0 ? uint8_t(-1-source) : base[source]);
    }
}

template<class F>
static void sources_read(const LayoutEdit& e,F visit) {
    for (int j=0;j<int(e.after.size());++j) if (e.before[j]!=e.after[j]) {
        if (e.before[j]>=0) visit(e.before[j]);
        if (e.after[j]>=0) visit(e.after[j]);
    }
}

static void layout_pairs(Solver& s,BaseLayout& trace) {
    auto& edits=trace.edits;
    if (edits.size()<2) return;
    const uint32_t wanted=uint32_t(crc32(0,trace.base.data(),s.size))^s.target;
    std::vector<int> child(s.size,-1),sibling(s.size,-1);
    std::vector<Solver::Weights> weights(s.size);
    auto w=Solver::last_weights();
    for (int i=s.size-1;i>=0;--i) {
        s.poll();
        int pred=trace.parent[i];
        if (pred>=0) { sibling[i]=child[pred]; child[pred]=i; }
        for (int b=0;b<8;++b) {
            weights[i][b]^=w[b];
            if (pred>=0) weights[pred][b]^=weights[i][b];
        }
        Solver::advance(w);
    }
    std::vector<int> offsets(s.size+1);
    std::unordered_map<uint32_t,std::vector<int>> by_crc;
    std::array<uint8_t,512> delta{};
    s.stats[7]+=edits.size();
    for (int i=0;i<int(edits.size());++i) {
        s.poll();
        auto& e=edits[i];
        auto next=std::lower_bound(edits.begin()+i+1,edits.end(),e.join,
                                   [](const LayoutEdit& b,int end){return b.begin<end;});
        s.stats[9]+=size_t(edits.end()-next);
        single_delta(e,trace.base,delta.data());
        e.syndrome=effect(e,trace.parent,weights,delta.data());
        by_crc[e.syndrome].push_back(i);
        sources_read(e,[&](int pos){ ++offsets[pos+1]; });
    }
    for (int i=0;i<s.size;++i) offsets[i+1]+=offsets[i];
    std::vector<int> readers(offsets.back());
    {
        auto cursor=offsets;
        for (int i=0;i<int(edits.size());++i)
            sources_read(edits[i],[&](int pos){ readers[cursor[pos]++]=i; });
    }

    std::vector<uint8_t> changed(s.size);
    std::vector<int> marked(edits.size(),-1),touched,interacting;
    auto hit=[&](int first,int second) {
        Flip a(s.raw,first),b(s.raw,second);
        ++s.stats[6]; s.verify(Mask{first,second});
    };
    for (int i=0;i<int(edits.size());++i) {
        s.poll();
        const auto& a=edits[i];
        single_delta(a,trace.base,delta.data());
        touched.clear(); interacting.clear();
        for (int j=0;j<int(a.after.size());++j) if (delta[j]) {
            changed[a.start+j]=delta[j]; touched.push_back(a.start+j);
        }
        for (size_t t=0;t<touched.size();++t) {
            s.poll();
            int pos=touched[t];
            for (int c=child[pos];c>=0;c=sibling[c]) if (c>=a.start+int(a.after.size())) {
                changed[c]=changed[pos]; touched.push_back(c);
            }
            for (int r=offsets[pos];r<offsets[pos+1];++r) {
                int b=readers[r];
                if (edits[b].begin>=a.join && marked[b]!=i) {
                    marked[b]=i; interacting.push_back(b);
                }
            }
        }
        auto row=by_crc.find(wanted^a.syndrome);
        if (row!=by_crc.end()) for (int j:row->second)
            if (edits[j].begin>=a.join && marked[j]!=i) hit(a.bit,edits[j].bit);

        // A changes history read by B. Each byte of B has exactly one
        // pre-region source or is a constant, on each of the two paths.
        s.stats[8]+=interacting.size();
        for (int j:interacting) {
            s.poll();
            const auto& b=edits[j];
            for (int k=0;k<int(b.after.size());++k) {
                int old=b.before[k], replacement=b.after[k];
                delta[k]=(old<0 ? 0 : changed[old])^(replacement<0 ? 0 : changed[replacement]);
            }
            uint32_t cross=effect(b,trace.parent,weights,delta.data());
            if ((a.syndrome^b.syndrome^cross)==wanted) {
                if (cross) ++s.stats[10];
                hit(a.bit,b.bit);
            }
        }
        for (int pos:touched) changed[pos]=0;
    }
}
