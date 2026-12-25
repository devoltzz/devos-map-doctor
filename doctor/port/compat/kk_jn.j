//@GLOBALS
hashtable KKJN_db=null
hashtable KKJN_dbt=null
hashtable KKJN_dbf=null
hashtable KKJN_cont=null
boolean KKJN_blob_lit=false
string array KKJN_rec
integer array KKJN_reclit
boolean KKJN_dano_avisado=false
integer KKJN_lidos=0
integer KKJN_espera=0
boolean KKJN_curto=false
integer KKJN_cg_lidos=0
integer KKJN_cg_espera=0
boolean KKJN_cg_curto=false
boolean KKJN_encolhe_avisado=false
integer KKJN_nrec=0
string array KKJN_pbuf
integer KKJN_wescritas=0
string KKJN_cg_obj=""
string KKJN_cg_base=""
integer KKJN_cg_p=0
integer KKJN_cg_parts=0
string KKJN_cg_resto=""
constant integer KKJN_CARGA_PENDENTE=-100
constant integer KKJN_CARGA_POR_TIQUE=8
string array KKJN_sp_s
string array KKJN_sp_sub
integer array KKJN_sp_k1
integer array KKJN_sp_i
integer KKJN_reclen=0
string KKJN_wbuf=""
integer KKJN_wi=0
string KKJN_wbase=""
integer KKJN_wpart=0
string KKJN_resto=""
string KKJN_lobj=""
boolean KKJN_parte_ok=false
integer KKJN_nslots=0
integer array KKJN_slot
string array KKJN_slotOrig
boolean KKJN_slotSaved=false
boolean KKJN_pronto=false
constant string KKJN_PASTA="{{KK_JN_PASTA}}"
constant integer KKJN_ABIL={{KK_JN_HABILIDADE}}
constant string KKJN_ABIL_TXT="{{KK_JN_HABILIDADE}}"
constant string KKJN_SALVO="{{KK_JN_SALVO}}"
constant string KKJN_DIARIO="{{KK_JN_DIARIO}}"
constant string KKJN_MARCA="@"
constant integer KKJN_TRECHO=170
string KKJN_C2=""
constant string KKJN_GRAU="°"
constant string KKJN_HANGUL="가각갂갃간갅갆갇갈갉갊갋갌갍갎갏감갑값갓갔강갖갗갘같갚갛개객갞갟갠갡갢갣갤갥갦갧갨갩갪갫갬갭갮갯갰갱갲갳갴갵갶갷갸갹갺갻갼갽갾갿"
constant string KKJN_B64="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
integer array KKJN_b64i
hashtable KKJN_b64to=null
hashtable KKJN_b64fr=null
integer KKJN_b64n=0
constant string KKJN_B64RX="^([A-Za-z0-9+/]{4})*([A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$"
constant string KKJN_LATIN1=" ¡¢£¤¥¦§¨©ª«¬­®¯°±²³´µ¶·¸¹º»¼½¾¿ÀÁÂÃÄÅÆÇÈÉÊËÌÍÎÏÐÑÒÓÔÕÖ×ØÙÚÛÜÝÞßàáâãäåæçèéêëìíîïðñòóôõö÷øùúûüýþÿ"
constant string KKJN_NBSP=" "
real KKJN_vel_ataque=5.0
integer KKJN_atraso=100
constant string KKJN_ESP_CJK="　"
//{{KK_SE:KK_JN_BASE}}
constant string KKJN_BASE="{{KK_JN_BASE_CAMPOS}}"
integer KKJN_nbase=0
//{{KK_FIMSE:KK_JN_BASE}}
//{{KK_SE:KK_JN_REGEX}}
integer array KKRX_op
integer array KKRX_a
integer array KKRX_b
integer array KKRX_d
string array KKRX_s
integer array KKRX_lo
integer array KKRX_hi
string array KKRX_ls
integer array KKRX_pend
integer array KKRX_spc
integer array KKRX_ssp
string array KKRX_mt
string array KKRX_mp
integer array KKRX_mi
string array KKRX_mr
integer array KKRX_me
boolean array KKRX_mv
string array KKRX_dt
boolean array KKRX_dv
hashtable KKRX_dic=null
integer KKRX_top=0
integer KKRX_nr=0
integer KKRX_np=0
integer KKRX_sp=0
string KKRX_pat=""
integer KKRX_pn=0
integer KKRX_pp=0
boolean KKRX_erro=false
string KKRX_str=""
integer KKRX_n=0
integer KKRX_passos=0
boolean KKRX_estouro=false
integer KKRX_fim=0
integer KKRX_prox=0
integer KKRX_pmodo=0
string KKRX_plit=""
integer KKRX_rv=0
integer KKRX_qm=0
integer KKRX_qn=0
string KKRX_et=""
boolean KKRX_en=false
integer KKRX_rc=0
integer KKRX_nl=0
integer KKRX_carimbo=0
integer array KKRX_reg
integer array KKRX_vis
integer array KKRX_wl
constant integer KKRX_TETO=6000
constant integer KKRX_CODIGO=6000
constant integer KKRX_GUARDA=12000
constant integer KKRX_PILHA=4000
hashtable KKRX_pt=null
string array KKRX_ppat
integer array KKRX_pini
integer array KKRX_pmod
string array KKRX_plt
string array KKRX_preq
boolean array KKRX_pok
integer KKRX_npat=0
integer KKRX_ini=0
integer KKRX_livre=0
integer KKRX_livre_c=0
string KKRX_req=""
integer array KKJN_mk
string array KKJN_ma
string array KKJN_mb
string array KKJN_mc
string array KKJN_mr
integer array KKJN_mn
integer KKJN_mv=0
//{{KK_FIMSE:KK_JN_REGEX}}
//{{KK_SE:KK_JN_CARTAO}}
hashtable KKJN_cb=null
integer array KKJN_cb_id
integer array KKJN_cb_hab
unit KKJN_cb_u=null
real KKJN_cb_t=-1.0
timer KKJN_cb_relogio=null
hashtable KKJN_cb_fora=InitHashtable()
constant integer KKJN_CB_DADO=2126512128
//{{KK_FIMSE:KK_JN_CARTAO}}
//{{KK_SE:KK_JN_INFO}}
framehandle array KKJN_info_f
integer KKJN_info_n=17
integer KKJN_info_tent=0
timer KKJN_info_t=CreateTimer()
boolean KKJN_info_on=false
//{{KK_FIMSE:KK_JN_INFO}}
//{{KK_SE:KK_JN_RELOGIO}}
timer KKJN_relogio=CreateTimer()
integer KKJN_relogio_base=0
//{{KK_FIMSE:KK_JN_RELOGIO}}
//{{KK_SE:KK_JN_RELOGIO_SALVO}}
timer KKJN_relogio_grava=CreateTimer()
//{{KK_FIMSE:KK_JN_RELOGIO_SALVO}}
//{{KK_SE:KK_JN_GERACAO}}
integer KKJN_wger=0
boolean KKJN_ger_avisado=false
string KKJN_ger_dir=""
string KKJN_ger_log=""
//{{KK_FIMSE:KK_JN_GERACAO}}
//@ENDGLOBALS

function KKJN_Esc takes string s returns string
    local integer n
    local integer i=0
    local string r=""
    local string b
    if s==null then
        return ""
    endif
    set n=StringLength(s)
    loop
        exitwhen i>=n
        set b=SubString(s, i, i+1)
        exitwhen b=="\\" or b==";" or b=="\n" or b=="\r"
        set i=i+1
    endloop
    if i>=n then
        return s
    endif
    set r=SubString(s, 0, i)
    loop
        exitwhen i>=n
        set b=SubString(s, i, i+1)
        if b=="\\" then
            set r=r+"\\\\"
        elseif b==";" then
            set r=r+"\\;"
        elseif b=="\n" then
            set r=r+"\\n"
        elseif b=="\r" then
            set r=r+"\\r"
        else
            set r=r+b
        endif
        set i=i+1
    endloop
    return r
endfunction

function KKJN_Unesc takes string s returns string
    local integer n
    local integer i=0
    local string r=""
    local string b
    if s==null then
        return ""
    endif
    set n=StringLength(s)
    loop
        exitwhen i>=n
        exitwhen SubString(s, i, i+1)=="\\"
        set i=i+1
    endloop
    if i>=n then
        return s
    endif
    set r=SubString(s, 0, i)
    loop
        exitwhen i>=n
        set b=SubString(s, i, i+1)
        if b=="\\" and i+1<n then
            set b=SubString(s, i+1, i+2)
            if b=="n" then
                set r=r+"\n"
            elseif b=="r" then
                set r=r+"\r"
            else
                set r=r+b
            endif
            set i=i+2
        else
            set r=r+b
            set i=i+1
        endif
    endloop
    return r
endfunction

function KKJN_EscLit takes string s returns string
    local integer n
    local integer i=0
    local string r=""
    local string b
    if s==null then
        return ""
    endif
    set n=StringLength(s)
    loop
        exitwhen i>=n
        set b=SubString(s, i, i+1)
        exitwhen b=="\\" or b=="\"" or b=="\n" or b=="\r"
        set i=i+1
    endloop
    if i>=n then
        return s
    endif
    set r=SubString(s, 0, i)
    loop
        exitwhen i>=n
        set b=SubString(s, i, i+1)
        if b=="\\" then
            set r=r+"\\\\"
        elseif b=="\"" then
            set r=r+"\\\""
        elseif b=="\n" or b=="\r" then
            set r=r+" "
        else
            set r=r+b
        endif
        set i=i+1
    endloop
    return r
endfunction

function KKJN_LenLit takes string s returns integer
    local integer n=StringLength(s)
    local integer i=0
    local integer r=n
    local string b
    loop
        exitwhen i>=n
        set b=SubString(s, i, i+1)
        if b=="\\" or b=="\"" then
            set r=r+1
        endif
        set i=i+1
    endloop
    return r
endfunction

function KKJN_CorteLit takes string s,integer lim returns integer
    local integer n=StringLength(s)
    local integer i=0
    local integer usado=0
    local integer c
    local string b
    loop
        exitwhen i>=n
        set b=SubString(s, i, i+1)
        set c=1
        if b=="\\" or b=="\"" then
            set c=2
        endif
        exitwhen usado+c>lim
        set usado=usado+c
        set i=i+1
    endloop
    return i
endfunction

function KKJN_PosB takes string s,string sub,integer start returns integer
    local integer n=StringLength(s)
    local integer m=StringLength(sub)
    local integer i=start
    if m<=0 then
        return -1
    endif
    if i<0 then
        set i=0
    endif
    loop
        exitwhen i+m>n
        if SubString(s, i, i+m)==sub then
            return i
        endif
        set i=i+1
    endloop
    return -1
endfunction

function KKJN_Especial takes string s returns boolean
    local integer n=StringLength(s)
    local integer i=0
    local string b
    loop
        exitwhen i>=n
        set b=SubString(s, i, i+1)
        if b==";" or b=="\\" or b=="\"" or b=="\n" or b=="\r" or b=="%" or b=="<" or b==">" then
            return true
        endif
        set i=i+1
    endloop
    return false
endfunction

function KKJN_Esc2 takes string s,string p returns string
    local integer n=StringLength(s)
    local integer i=0
    local string r=""
    local string b
    loop
        exitwhen i>=n
        set b=SubString(s, i, i+1)
        if b=="#" then
            set r=r+p+"23"
        elseif b=="%" then
            set r=r+p+"25"
        elseif b==";" then
            set r=r+p+"3B"
        elseif b=="\\" then
            set r=r+p+"5C"
        elseif b=="\"" then
            set r=r+p+"22"
        elseif b=="\n" then
            set r=r+p+"0A"
        elseif b=="\r" then
            set r=r+p+"0D"
        elseif b=="=" then
            set r=r+p+"3D"
        elseif b=="<" then
            set r=r+p+"3C"
        elseif b==">" then
            set r=r+p+"3E"
        else
            set r=r+b
        endif
        set i=i+1
    endloop
    return r
endfunction

function KKJN_Unesc2 takes string s,string p returns string
    local integer n=StringLength(s)
    local integer i=0
    local string r=""
    local string c
    if KKJN_PosB(s, p, 0)<0 then
        return s
    endif
    loop
        exitwhen i>=n
        set c=SubString(s, i, i+1)
        if c==p and i+2<n+1 then
            set c=SubString(s, i+1, i+3)
            if c=="23" then
                set r=r+"#"
            elseif c=="25" then
                set r=r+"%"
            elseif c=="3B" then
                set r=r+";"
            elseif c=="5C" then
                set r=r+"\\"
            elseif c=="22" then
                set r=r+"\""
            elseif c=="0A" then
                set r=r+"\n"
            elseif c=="0D" then
                set r=r+"\r"
            elseif c=="3D" then
                set r=r+"="
            elseif c=="3C" then
                set r=r+"<"
            elseif c=="3E" then
                set r=r+">"
            else
                set r=r+p+c
            endif
            set i=i+3
        else
            set r=r+c
            set i=i+1
        endif
    endloop
    return r
endfunction

function KKJN_RecS takes string nome,string valor returns string
    if KKJN_Especial(nome) or KKJN_Especial(valor) then
        return "q|"+KKJN_Esc2(nome, "#")+"="+KKJN_Esc2(valor, "#")+";"
    endif
    return "s|"+nome+"="+valor+";"
endfunction
//{{KK_SE:KK_JN_REGEX}}

function KKJN_MAcha takes integer tag,string a,string b,string c returns boolean
    local integer h=StringHash(a)/2+StringHash(b)/4+StringHash(c)/8+tag*131
    set h=h-(h/4096)*4096
    if h<0 then
        set h=h+4096
    endif
    set KKJN_mv=h
    return KKJN_mk[h]==tag and KKJN_ma[h]==a and KKJN_mb[h]==b and KKJN_mc[h]==c
endfunction

function KKJN_MPoe takes integer tag,string a,string b,string c,string r,integer n returns string
    set KKJN_mk[KKJN_mv]=tag
    set KKJN_ma[KKJN_mv]=a
    set KKJN_mb[KKJN_mv]=b
    set KKJN_mc[KKJN_mv]=c
    set KKJN_mr[KKJN_mv]=r
    set KKJN_mn[KKJN_mv]=n
    return r
endfunction
//{{KK_FIMSE:KK_JN_REGEX}}

function KKJN_UKey takes string user returns string
    if user==null then
        return ""
    endif
    return StringCase(user, false)
endfunction

function KKJN_ObjChar takes string user,string ch returns string
    if ch==null then
        set ch=""
    endif
    return "c|"+user+"|"+ch
endfunction

function KKJN_ObjUser takes string user,string ns returns string
    if ns==null then
        set ns=""
    endif
    return "u|"+user+"|"+ns
endfunction

function KKJN_Dir takes string user returns string
    return KKJN_PASTA+"u"+I2S(StringHash(user))+"\\"
endfunction

function KKJN_BaseChar takes string user,string ch returns string
    if ch==null then
        set ch=""
    endif
    return KKJN_Dir(user)+"chr_"+I2S(StringHash(ch))+"_"
endfunction

function KKJN_BaseUser takes string user,string ns returns string
    if ns==null then
        set ns=""
    endif
    return KKJN_Dir(user)+"usr_"+I2S(StringHash(ns))+"_"
endfunction

function KKJN_BaseIndex takes string user returns string
    return KKJN_Dir(user)+"index_"
endfunction

function KKJN_AKey takes string user returns integer
    return StringHash("A"+user)
endfunction

function KKJN_IKey takes string user returns integer
    return StringHash("I"+user)
endfunction

function KKJN_TipoFunc takes integer tipo returns string
    if tipo==0 then
        return "BlzSetAbilityTooltip"
    elseif tipo==1 then
        return "BlzSetAbilityExtendedTooltip"
    elseif tipo==2 then
        return "BlzSetAbilityActivatedTooltip"
    elseif tipo==3 then
        return "BlzSetAbilityActivatedExtendedTooltip"
    elseif tipo==4 then
        return "BlzSetAbilityResearchTooltip"
    endif
    return "BlzSetAbilityResearchExtendedTooltip"
endfunction

function KKJN_TipoGet takes integer tipo returns string
    if tipo==0 then
        return BlzGetAbilityTooltip(KKJN_ABIL, 0)
    elseif tipo==1 then
        return BlzGetAbilityExtendedTooltip(KKJN_ABIL, 0)
    elseif tipo==2 then
        return BlzGetAbilityActivatedTooltip(KKJN_ABIL, 0)
    elseif tipo==3 then
        return BlzGetAbilityActivatedExtendedTooltip(KKJN_ABIL, 0)
    elseif tipo==4 then
        return BlzGetAbilityResearchTooltip(KKJN_ABIL, 0)
    endif
    return BlzGetAbilityResearchExtendedTooltip(KKJN_ABIL, 0)
endfunction

function KKJN_TipoSet takes integer tipo,string s returns nothing
    if s==null then
        set s=""
    endif
    if tipo==0 then
        call BlzSetAbilityTooltip(KKJN_ABIL, s, 0)
    elseif tipo==1 then
        call BlzSetAbilityExtendedTooltip(KKJN_ABIL, s, 0)
    elseif tipo==2 then
        call BlzSetAbilityActivatedTooltip(KKJN_ABIL, s, 0)
    elseif tipo==3 then
        call BlzSetAbilityActivatedExtendedTooltip(KKJN_ABIL, s, 0)
    elseif tipo==4 then
        call BlzSetAbilityResearchTooltip(KKJN_ABIL, s, 0)
    else
        call BlzSetAbilityResearchExtendedTooltip(KKJN_ABIL, s, 0)
    endif
endfunction

function KKJN_Sonda takes nothing returns nothing
    local integer tipo=0
    local string orig
    local string teste
    set KKJN_nslots=0
    loop
        exitwhen tipo>5
        set orig=KKJN_TipoGet(tipo)
        set teste=KKJN_MARCA+"KKJN"+I2S(tipo)
        call KKJN_TipoSet(tipo, teste)
        if KKJN_TipoGet(tipo)==teste then
            set KKJN_slot[KKJN_nslots]=tipo
            set KKJN_nslots=KKJN_nslots+1
        endif
        call KKJN_TipoSet(tipo, orig)
        set tipo=tipo+1
    endloop
endfunction

function KKJN_SlotRaw takes integer slot returns string
    return KKJN_TipoGet(KKJN_slot[slot])
endfunction

function KKJN_SlotGet takes integer slot returns string
    local string s=KKJN_SlotRaw(slot)
    if s==null or SubString(s, 0, 1)!=KKJN_MARCA then
        return ""
    endif
    return SubString(s, 1, StringLength(s))
endfunction

function KKJN_SlotSave takes nothing returns nothing
    local integer i=0
    if KKJN_slotSaved then
        return
    endif
    loop
        exitwhen i>=KKJN_nslots
        set KKJN_slotOrig[i]=KKJN_SlotRaw(i)
        if KKJN_slotOrig[i]==null then
            set KKJN_slotOrig[i]=""
        endif
        set i=i+1
    endloop
    set KKJN_slotSaved=true
endfunction

function KKJN_SlotRestore takes nothing returns nothing
    local integer i=0
    if not KKJN_slotSaved then
        return
    endif
    loop
        exitwhen i>=KKJN_nslots
        call KKJN_TipoSet(KKJN_slot[i], KKJN_slotOrig[i])
        set i=i+1
    endloop
endfunction

function KKJN_SlotClear takes nothing returns nothing
    local integer i=0
    call KKJN_SlotSave()
    loop
        exitwhen i>=KKJN_nslots
        call KKJN_TipoSet(KKJN_slot[i], KKJN_MARCA)
        set i=i+1
    endloop
endfunction

function KKJN_WriteSlot takes integer slot,string s returns nothing
    call Preload("\")\ncall "+KKJN_TipoFunc(KKJN_slot[slot])+"("+KKJN_ABIL_TXT+",\""+KKJN_MARCA+KKJN_EscLit(s)+"\",0)\n//")
endfunction

function KKJN_WriteSlotCru takes integer slot,string s returns nothing
    call Preload("\")\ncall "+KKJN_TipoFunc(KKJN_slot[slot])+"("+KKJN_ABIL_TXT+",\""+KKJN_MARCA+s+"\",0)\n//")
endfunction

function KKJN_SlotTudo takes nothing returns string
    local integer s=0
    local string r=""
    loop
        exitwhen s>=KKJN_nslots
        set r=r+KKJN_SlotGet(s)
        set s=s+1
    endloop
    return r
endfunction

function KKJN_SlotHead takes string s returns string
    local integer p
    if s==null or SubString(s, 0, 1)!="#" then
        return "0"
    endif
    set p=KKJN_PosB(s, ";", 0)
    if p<0 then
        return "0"
    endif
    return SubString(s, 1, p)
endfunction

//{{KK_SE:KK_JN_BASE}}
function KKJN_BaseDigito takes string c returns boolean
    return c!="" and KKJN_PosB("0123456789", c, 0)>=0
endfunction

function KKJN_BaseGuarda takes string nome,integer v returns nothing
    call SaveInteger(KKJN_cont, 1, StringHash(nome), v)
    set KKJN_nbase=KKJN_nbase+1
endfunction

function KKJN_BaseRegistro takes string rec returns nothing
    local integer e=KKJN_PosB(rec, "=", 0)
    local integer d
    local integer k
    local integer a
    local integer b
    local integer v
    local string nome
    local string pre
    if e<1 then
        return
    endif
    set nome=SubString(rec, 0, e)
    set v=S2I(SubString(rec, e+1, StringLength(rec)))
    set d=KKJN_PosB(nome, "..", 0)
    if d<1 then
        call KKJN_BaseGuarda(nome, v)
        return
    endif
    set k=d
    loop
        exitwhen k<=0
        exitwhen not KKJN_BaseDigito(SubString(nome, k-1, k))
        set k=k-1
    endloop
    if k==d then
        call KKJN_BaseGuarda(nome, v)
        return
    endif
    set pre=SubString(nome, 0, k)
    set a=S2I(SubString(nome, k, d))
    set b=S2I(SubString(nome, d+2, StringLength(nome)))
    loop
        exitwhen a>b
        call KKJN_BaseGuarda(pre+I2S(a), v)
        set a=a+1
    endloop
endfunction

function KKJN_BaseLe takes nothing returns nothing
    local integer n=StringLength(KKJN_BASE)
    local integer i=0
    local integer j
    loop
        exitwhen i>=n
        set j=KKJN_PosB(KKJN_BASE, ";", i)
        if j<0 then
            set j=n
        endif
        if j>i then
            call KKJN_BaseRegistro(SubString(KKJN_BASE, i, j))
        endif
        set i=j+1
    endloop
endfunction

function KKJN_Base takes string fld,integer v returns integer
    local integer h=StringHash(fld)
    local integer b
    if not HaveSavedInteger(KKJN_cont, 1, h) then
        return v
    endif
    set b=LoadInteger(KKJN_cont, 1, h)
    if b>v then
        return b
    endif
    return v
endfunction
//{{KK_FIMSE:KK_JN_BASE}}

function KKJN_init takes nothing returns nothing
    local integer i=0
    if KKJN_pronto then
        return
    endif
    set KKJN_db=InitHashtable()
    set KKJN_dbt=InitHashtable()
    set KKJN_dbf=InitHashtable()
    set KKJN_cont=InitHashtable()
    set KKJN_b64to=InitHashtable()
    set KKJN_b64fr=InitHashtable()
    loop
        exitwhen i>=64
        call SaveBoolean(KKJN_cont, 0, StringHash(SubString(KKJN_GRAU, 0, 1)+SubString(KKJN_HANGUL, i*3+2, i*3+3)), true)
        set i=i+1
    endloop
    set KKJN_C2=SubString(KKJN_GRAU, 0, 1)
    set i=0
    loop
        exitwhen i>=96
        call SaveBoolean(KKJN_cont, 2, StringHash(SubString(KKJN_LATIN1, i*2, i*2+2)), true)
        set i=i+1
    endloop
    set i=0
    loop
        exitwhen i>=64
        set KKJN_b64i[DB_ord(SubString(KKJN_B64, i, i+1))]=i+1
        set i=i+1
    endloop
    call KKJN_Sonda()
    //{{KK_SE:KK_JN_BASE}}
    call KKJN_BaseLe()
    //{{KK_FIMSE:KK_JN_BASE}}
    //{{KK_SE:KK_JN_REGEX}}
    set KKRX_dic=InitHashtable()
    set KKRX_pt=InitHashtable()
    //{{KK_FIMSE:KK_JN_REGEX}}
    //{{KK_SE:KK_JN_CARTAO}}
    set KKJN_cb=InitHashtable()
    set KKJN_cb_relogio=CreateTimer()
    call TimerStart(KKJN_cb_relogio, 1000000.0, false, null)
    set i=0
    loop
        exitwhen i>=12
        set KKJN_cb_id[i]=DzFrameGetCommandBarButton(i/4, i-(i/4)*4)
        if KKJN_cb_id[i]!=0 then
            call SaveInteger(KKJN_cb, 0, KKJN_cb_id[i]+400, i+1)
            call SaveInteger(KKJN_cb, 0, KKJN_cb_id[i]+312, i+17)
        endif
        set i=i+1
    endloop
    //{{KK_FIMSE:KK_JN_CARTAO}}
    //{{KK_SE:KK_JN_RELOGIO}}
    set KKJN_relogio_base=1767225600+GetRandomInt(0, 2999)*86400
    call TimerStart(KKJN_relogio, 1000000.0, false, null)
    //{{KK_FIMSE:KK_JN_RELOGIO}}
    //{{KK_SE:KK_JN_GERACAO}}
    set KKJN_ger_dir=KKJN_Dir(KKJN_UKey(GetPlayerName(GetLocalPlayer())))
    //{{KK_FIMSE:KK_JN_GERACAO}}
    set KKJN_pronto=true
endfunction

function KKJN_TemLit takes string s returns boolean
    local integer n=StringLength(s)
    local integer i=0
    local string b
    loop
        exitwhen i>=n
        set b=SubString(s, i, i+1)
        if b=="\\" or b=="\"" or b=="\n" or b=="\r" then
            return true
        endif
        set i=i+1
    endloop
    return false
endfunction

function KKJN_PoeCampo takes string obj,string fld,integer tipo,string sval,integer ival,string rec,boolean lit returns nothing
    local integer vk=StringHash(obj)
    local integer fk=StringHash("F"+obj)
    local integer rk=StringHash("R"+obj)
    local integer h=StringHash(fld)
    local integer n
    local string nome=fld
    if not HaveSavedInteger(KKJN_dbf, fk, h) then
        set n=LoadInteger(KKJN_dbf, fk, -1)
        call SaveStr(KKJN_dbf, fk, n, fld)
        call SaveInteger(KKJN_dbf, fk, h, n)
        call SaveInteger(KKJN_dbf, fk, -1, n+1)
    else
        set nome=LoadStr(KKJN_dbf, fk, LoadInteger(KKJN_dbf, fk, h))
        if nome==fld and HaveSavedString(KKJN_dbf, rk, h) and LoadInteger(KKJN_dbt, vk, h)==tipo then
            if tipo==1 then
                if LoadStr(KKJN_db, vk, h)==sval then
                    return
                endif
            elseif LoadInteger(KKJN_db, vk, h)==ival then
                return
            endif
        endif
    endif
    call SaveBoolean(KKJN_dbf, vk, -4, true)
    call SaveInteger(KKJN_dbt, vk, h, tipo)
    if tipo==1 then
        call SaveStr(KKJN_db, vk, h, sval)
    else
        call SaveInteger(KKJN_db, vk, h, ival)
    endif
    if rec==null or rec=="" or nome!=fld then
        if tipo==1 then
            set rec=KKJN_RecS(nome, sval)
        else
            set rec="i|"+KKJN_Esc(nome)+"="+I2S(ival)+";"
        endif
        set lit=KKJN_TemLit(rec)
    endif
    call SaveStr(KKJN_dbf, rk, h, rec)
    call SaveBoolean(KKJN_dbf, rk, h, lit)
endfunction

function KKJN_SetFieldS takes string obj,string fld,string value returns nothing
    call KKJN_PoeCampo(obj, fld, 1, value, 0, "", false)
endfunction

function KKJN_SetFieldI takes string obj,string fld,integer value returns nothing
    call KKJN_PoeCampo(obj, fld, 0, "", value, "", false)
endfunction

function KKJN_RemoveField takes string obj,string fld returns nothing
    local integer vk=StringHash(obj)
    local integer fk=StringHash("F"+obj)
    local integer h=StringHash(fld)
    if not HaveSavedInteger(KKJN_dbf, fk, h) then
        return
    endif
    call SaveBoolean(KKJN_dbf, vk, -4, true)
    call SaveStr(KKJN_dbf, fk, LoadInteger(KKJN_dbf, fk, h), "")
    call RemoveSavedInteger(KKJN_dbf, fk, h)
    call RemoveSavedInteger(KKJN_dbt, vk, h)
    call RemoveSavedString(KKJN_db, vk, h)
    call RemoveSavedInteger(KKJN_db, vk, h)
    call RemoveSavedString(KKJN_dbf, StringHash("R"+obj), h)
    call RemoveSavedBoolean(KKJN_dbf, StringHash("R"+obj), h)
endfunction

function KKJN_ClearObj takes string obj returns nothing
    call SaveBoolean(KKJN_dbf, StringHash(obj), -4, true)
    call FlushChildHashtable(KKJN_db, StringHash(obj))
    call FlushChildHashtable(KKJN_dbt, StringHash(obj))
    call FlushChildHashtable(KKJN_dbf, StringHash("F"+obj))
    call FlushChildHashtable(KKJN_dbf, StringHash("R"+obj))
endfunction

function KKJN_GetI takes string obj,string fld returns integer
    local integer vk=StringHash(obj)
    local integer h=StringHash(fld)
    if not HaveSavedInteger(KKJN_dbt, vk, h) then
        return 0
    endif
    if LoadInteger(KKJN_dbt, vk, h)==1 then
        return S2I(LoadStr(KKJN_db, vk, h))
    endif
    return LoadInteger(KKJN_db, vk, h)
endfunction

function KKJN_GetS takes string obj,string fld returns string
    local integer vk=StringHash(obj)
    local integer h=StringHash(fld)
    if not HaveSavedInteger(KKJN_dbt, vk, h) then
        return ""
    endif
    if LoadInteger(KKJN_dbt, vk, h)==1 then
        return LoadStr(KKJN_db, vk, h)
    endif
    return I2S(LoadInteger(KKJN_db, vk, h))
endfunction

function KKJN_ParseRecs takes string obj,string s returns nothing
    local integer i=0
    local integer n
    local integer start=0
    local string c
    local string rec
    local integer e
    local boolean esc=false
    local boolean aspas=false
    local string vtxt
    if s==null then
        return
    endif
    set n=StringLength(s)
    loop
        exitwhen i>=n
        set c=SubString(s, i, i+1)
        if c=="\\" then
            set esc=true
            set i=i+2
        elseif c==";" then
            set rec=SubString(s, start, i)
            if SubString(rec, 0, 2)=="#n" then
                set KKJN_espera=S2I(SubString(rec, 2, StringLength(rec)))
            endif
            if StringLength(rec)>=3 and SubString(rec, 0, 1)!="#" then
                set e=KKJN_PosB(rec, "=", 0)
                if e>1 then
                    set vtxt=SubString(rec, e+1, StringLength(rec))
                    set KKJN_lidos=KKJN_lidos+1
                    if SubString(rec, 0, 2)=="q|" then
                        call KKJN_SetFieldS(obj, KKJN_Unesc2(SubString(rec, 2, e), "#"), KKJN_Unesc2(vtxt, "#"))
                    elseif SubString(rec, 0, 2)=="p|" then
                        call KKJN_SetFieldS(obj, KKJN_Unesc2(SubString(rec, 2, e), "%"), KKJN_Unesc2(vtxt, "%"))
                    elseif SubString(rec, 0, 1)=="s" then
                        if esc then
                            call KKJN_SetFieldS(obj, KKJN_Unesc(SubString(rec, 2, e)), KKJN_Unesc(vtxt))
                        elseif SubString(rec, 1, 2)=="|" and not aspas then
                            call KKJN_PoeCampo(obj, SubString(rec, 2, e), 1, vtxt, 0, rec+";", aspas)
                        else
                            call KKJN_SetFieldS(obj, SubString(rec, 2, e), vtxt)
                        endif
                    elseif esc then
                        call KKJN_SetFieldI(obj, KKJN_Unesc(SubString(rec, 2, e)), S2I(vtxt))
                    elseif SubString(rec, 0, 2)=="i|" and I2S(S2I(vtxt))==vtxt then
                        call KKJN_PoeCampo(obj, SubString(rec, 2, e), 0, "", S2I(vtxt), rec+";", aspas)
                    else
                        call KKJN_SetFieldI(obj, SubString(rec, 2, e), S2I(vtxt))
                    endif
                endif
            endif
            set start=i+1
            set esc=false
            set aspas=false
            set i=i+1
        else
            if c=="\"" then
                set aspas=true
            endif
            set i=i+1
        endif
    endloop
    set KKJN_resto=SubString(s, start, n)
endfunction

function KKJN_BuildBlob takes string obj returns nothing
    local integer fk=StringHash("F"+obj)
    local integer vk=StringHash(obj)
    local integer rk=StringHash("R"+obj)
    local integer n=LoadInteger(KKJN_dbf, fk, -1)
    local integer i=0
    local integer h
    local string fld
    local string r
    local boolean lit
    set KKJN_nrec=0
    set KKJN_reclen=0
    set KKJN_blob_lit=false
    loop
        exitwhen i>=n or KKJN_nrec>=32000
        set fld=LoadStr(KKJN_dbf, fk, i)
        if fld!=null and fld!="" then
            set h=StringHash(fld)
            set lit=true
            if HaveSavedString(KKJN_dbf, rk, h) then
                set r=LoadStr(KKJN_dbf, rk, h)
                set lit=LoadBoolean(KKJN_dbf, rk, h)
                if lit then
                    set KKJN_blob_lit=true
                endif
            elseif LoadInteger(KKJN_dbt, vk, h)==1 then
                set r=KKJN_RecS(fld, LoadStr(KKJN_db, vk, h))
                set KKJN_blob_lit=true
            else
                set r="i|"+KKJN_Esc(fld)+"="+I2S(LoadInteger(KKJN_db, vk, h))+";"
                set KKJN_blob_lit=true
            endif
            if r==null then
                set r=""
            endif
            if lit then
                set KKJN_reclit[KKJN_nrec]=KKJN_LenLit(r)
            else
                set KKJN_reclit[KKJN_nrec]=StringLength(r)
            endif
            set KKJN_rec[KKJN_nrec]=r
            set KKJN_nrec=KKJN_nrec+1
            set KKJN_reclen=KKJN_reclen+StringLength(r)
        endif
        set i=i+1
    endloop
endfunction

function KKJN_WritePart takes nothing returns nothing
    local integer s=0
    local string b=KKJN_pbuf[KKJN_wpart]
    local integer c=KKJN_TRECHO
    call PreloadGenClear()
    call PreloadGenStart()
    loop
        exitwhen s>=KKJN_nslots or b==""
        if KKJN_blob_lit then
            set c=KKJN_CorteLit(b, KKJN_TRECHO)
            call KKJN_WriteSlot(s, SubString(b, 0, c))
        else
            set c=KKJN_TRECHO
            call KKJN_WriteSlotCru(s, SubString(b, 0, c))
        endif
        if StringLength(b)<=c then
            set b=""
        else
            set b=SubString(b, c, StringLength(b))
        endif
        set s=s+1
    endloop
    call PreloadGenEnd(KKJN_wbase+I2S(KKJN_wpart)+".pld")
    set KKJN_parte_ok=true
endfunction

function KKJN_Reparte takes integer parts returns integer
    local integer por=KKJN_nslots*KKJN_TRECHO
    local integer i=0
    local integer p=0
    local integer n
    local string b="#"+I2S(parts)+";#n"+I2S(KKJN_nrec)+";"
    local integer bl=StringLength(b)
    local string r
    local integer c
    //{{KK_SE:KK_JN_GERACAO}}
    set b=b+"#g"+I2S(KKJN_wger)+";"
    set bl=StringLength(b)
    //{{KK_FIMSE:KK_JN_GERACAO}}
    if KKJN_blob_lit then
        set por=KKJN_nslots*(KKJN_TRECHO-1)
    endif
    loop
        exitwhen i>=KKJN_nrec
        set r=KKJN_rec[i]
        set n=KKJN_reclit[i]
        if b!="" and bl+n>por and n<=por then
            set KKJN_pbuf[p]=b
            set p=p+1
            set b=""
            set bl=0
        endif
        set b=b+r
        set bl=bl+n
        loop
            exitwhen bl<=por
            if KKJN_blob_lit then
                set c=KKJN_CorteLit(b, por)
            else
                set c=por
            endif
            set KKJN_pbuf[p]=SubString(b, 0, c)
            set p=p+1
            set b=SubString(b, c, StringLength(b))
            if KKJN_blob_lit then
                set bl=KKJN_LenLit(b)
            else
                set bl=StringLength(b)
            endif
        endloop
        set i=i+1
    endloop
    if b!="" then
        set KKJN_pbuf[p]=b
        set p=p+1
    endif
    return p
endfunction

function KKJN_WriteParts takes string base returns nothing
    local integer parts=1
    local integer q
    local integer wk=StringHash("W"+base)
    if KKJN_nslots<1 then
        return
    endif
    loop
        set q=KKJN_Reparte(parts)
        exitwhen q<=parts
        set parts=q
    endloop
    loop
        exitwhen q>=parts
        set KKJN_pbuf[q]=""
        set q=q+1
    endloop
    set KKJN_wbase=base
    set KKJN_wpart=0
    loop
        exitwhen KKJN_wpart>=parts
        if not HaveSavedString(KKJN_dbf, wk, KKJN_wpart) or LoadStr(KKJN_dbf, wk, KKJN_wpart)!=KKJN_pbuf[KKJN_wpart] then
            call KKJN_WritePart()
            call SaveStr(KKJN_dbf, wk, KKJN_wpart, KKJN_pbuf[KKJN_wpart])
            set KKJN_wescritas=KKJN_wescritas+1
        endif
        set KKJN_wpart=KKJN_wpart+1
    endloop
    set KKJN_nrec=0
endfunction

function KKJN_FatiaCurta takes nothing returns boolean
    local integer s=0
    local string t
    loop
        exitwhen s+1>=KKJN_nslots
        set t=KKJN_SlotGet(s)
        if StringLength(t)<KKJN_TRECHO-1 and KKJN_SlotGet(s+1)!="" then
            if KKJN_LenLit(t)<KKJN_TRECHO-1 and (KKJN_PosB(KKJN_SlotTudo(), "p|", 0)>=0 or KKJN_PosB(KKJN_SlotTudo(), "%", 0)>=0) then
                return true
            endif
        endif
        set s=s+1
    endloop
    return false
endfunction

function KKJN_LoadPart takes nothing returns nothing
    local integer s=0
    if KKJN_FatiaCurta() then
        set KKJN_curto=true
    endif
    loop
        exitwhen s>=KKJN_nslots
        call KKJN_ParseRecs(KKJN_lobj, KKJN_resto+KKJN_SlotGet(s))
        set s=s+1
    endloop
    set KKJN_parte_ok=true
endfunction

function KKJN_Dano takes string obj returns nothing
    call SaveBoolean(KKJN_dbf, StringHash(obj), -6, true)
    if not KKJN_dano_avisado then
        set KKJN_dano_avisado=true
        call DisplayTimedTextToPlayer(GetLocalPlayer(), 0, 0, 60, "|cffff4040[Save] Your save file is damaged (an older version of the map cut one of its lines). It was left untouched and NOTHING will be saved this game, so it stays safe. Repair it with the save repair tool (ask on the map's Discord) and load again.|r")
    endif
endfunction

//{{KK_SE:KK_JN_GERACAO}}
function KKJN_GerBase takes string base,integer g returns string
    if g<1 then
        return base
    endif
    return base+"g"+I2S(g)+"_"
endfunction

function KKJN_GerNum takes string s returns integer
    local integer p
    local integer q
    if s==null then
        return 0
    endif
    set p=KKJN_PosB(s, "#g", 0)
    if p<0 then
        return 0
    endif
    set q=KKJN_PosB(s, ";", p+2)
    if q<0 then
        return 0
    endif
    return S2I(SubString(s, p+2, q))
endfunction

function KKJN_GerDono takes string base returns boolean
    local integer n=StringLength(KKJN_ger_dir)
    if SubString(base, 0, StringLength(KKJN_PASTA)+1)!=KKJN_PASTA+"u" then
        return true
    endif
    return n>0 and SubString(base, 0, n)==KKJN_ger_dir
endfunction

function KKJN_GerDonoObj takes string obj returns boolean
    local integer q=KKJN_PosB(obj, "|", 2)
    if q<2 then
        return false
    endif
    return KKJN_Dir(SubString(obj, 2, q))==KKJN_ger_dir
endfunction

function KKJN_GerLe takes string base returns string
    local integer gk=StringHash("G"+base)
    local integer g
    local integer n=0
    if not HaveSavedInteger(KKJN_dbf, gk, 0) then
        call KKJN_SlotClear()
        call Preloader(base+"g.pld")
        set g=KKJN_GerNum(KKJN_SlotGet(0))
        if g<0 then
            set g=0
        endif
        loop
            exitwhen n>=1000
            call KKJN_SlotClear()
            call Preloader(base+"g"+I2S(g+1)+".pld")
            exitwhen KKJN_GerNum(KKJN_SlotGet(0))!=g+1
            set g=g+1
            set n=n+1
        endloop
        call SaveInteger(KKJN_dbf, gk, 0, g)
    endif
    return KKJN_GerBase(base, LoadInteger(KKJN_dbf, gk, 0))
endfunction

function KKJN_GerEscreve takes string base returns string
    local integer gk=StringHash("G"+base)
    if not HaveSavedInteger(KKJN_dbf, gk, 1) then
        if not HaveSavedInteger(KKJN_dbf, gk, 0) then
            call KKJN_GerLe(base)
            call KKJN_SlotRestore()
        endif
        call SaveInteger(KKJN_dbf, gk, 1, LoadInteger(KKJN_dbf, gk, 0)+1)
    endif
    set KKJN_wger=LoadInteger(KKJN_dbf, gk, 1)
    set KKJN_ger_log=base
    return KKJN_GerBase(base, KKJN_wger)
endfunction

function KKJN_GerFecha takes string base returns nothing
    local integer gk=StringHash("G"+base)
    local string t
    if KKJN_nslots<1 or LoadBoolean(KKJN_dbf, gk, 2) then
        return
    endif
    call SaveBoolean(KKJN_dbf, gk, 2, true)
    set t="#g"+I2S(LoadInteger(KKJN_dbf, gk, 1))+";"
    call PreloadGenClear()
    call PreloadGenStart()
    call KKJN_WriteSlotCru(0, t)
    call PreloadGenEnd(base+"g"+I2S(LoadInteger(KKJN_dbf, gk, 1))+".pld")
    call PreloadGenClear()
    call PreloadGenStart()
    call KKJN_WriteSlotCru(0, t)
    call PreloadGenEnd(base+"g.pld")
endfunction
//{{KK_FIMSE:KK_JN_GERACAO}}

function KKJN_ConfereCarga takes string obj,integer lidos,integer espera,boolean curto returns nothing
    if not curto and (espera<=0 or lidos>=espera) then
        return
    endif
    //{{KK_SE:KK_JN_GERACAO}}
    if not KKJN_ger_avisado and KKJN_GerDonoObj(obj) then
        set KKJN_ger_avisado=true
        call DisplayTimedTextToPlayer(GetLocalPlayer(), 0, 0, 30, "|cffffcc00[Save] Your save file was out of step (an older version of the map wrote it across two games). What could be read was loaded; your next save writes a fresh copy and the old file stays on disk.|r")
    endif
    return
    //{{KK_FIMSE:KK_JN_GERACAO}}
    call SaveBoolean(KKJN_dbf, StringHash(obj), -6, true)
    if not KKJN_encolhe_avisado then
        set KKJN_encolhe_avisado=true
        call DisplayTimedTextToPlayer(GetLocalPlayer(), 0, 0, 60, "|cffff4040[Save] Part of your save could not be read (it came back smaller than it was written). Your save file was left untouched and NOTHING will be saved this game, so it stays safe. Rebuild it with the save repair tool (ask on the map's Discord) and load again.|r")
    endif
endfunction

function KKJN_LoadObjRaw takes string obj,string base returns boolean
    local integer parts
    local integer p=0
    local integer wk
    call KKJN_ClearObj(obj)
    if KKJN_nslots<1 then
        return false
    endif
    //{{KK_SE:KK_JN_GERACAO}}
    set base=KKJN_GerLe(base)
    //{{KK_FIMSE:KK_JN_GERACAO}}
    set wk=StringHash("W"+base)
    if HaveSavedString(KKJN_dbf, wk, 0) then
        if LoadStr(KKJN_dbf, wk, 0)=="" then
            return false
        endif
        set parts=S2I(KKJN_SlotHead(LoadStr(KKJN_dbf, wk, 0)))
        if parts<1 then
            set parts=1
        endif
        set KKJN_resto=""
        loop
            exitwhen p>=parts
            call KKJN_ParseRecs(obj, KKJN_resto+LoadStr(KKJN_dbf, wk, p))
            set p=p+1
        endloop
        set KKJN_resto=""
        call SaveBoolean(KKJN_dbf, StringHash(obj), -4, false)
        call SaveStr(KKJN_dbf, StringHash(obj), -5, base)
        return true
    endif
    call KKJN_SlotClear()
    call Preloader(base+"0.pld")
    if KKJN_SlotGet(0)=="" then
        call KKJN_SlotClear()
        call Preloader(base+"1.pld")
        if KKJN_SlotGet(0)!="" then
            call KKJN_Dano(obj)
        endif
        return false
    endif
    set parts=S2I(KKJN_SlotHead(KKJN_SlotGet(0)))
    if parts<1 then
        set parts=1
    endif
    set KKJN_lobj=obj
    set KKJN_resto=""
    set KKJN_lidos=0
    set KKJN_espera=0
    set KKJN_curto=false
    loop
        exitwhen p>=parts
        if p>0 then
            call KKJN_SlotClear()
            call Preloader(base+I2S(p)+".pld")
            if KKJN_SlotGet(0)=="" then
                call KKJN_Dano(obj)
            endif
        endif
        call SaveStr(KKJN_dbf, StringHash("W"+base), p, KKJN_SlotTudo())
        call KKJN_LoadPart()
        set p=p+1
    endloop
    set KKJN_resto=""
    call KKJN_ConfereCarga(obj, KKJN_lidos, KKJN_espera, KKJN_curto)
    call SaveBoolean(KKJN_dbf, StringHash(obj), -4, false)
    call SaveStr(KKJN_dbf, StringHash(obj), -5, base)
    return true
endfunction

function KKJN_LeArquivo takes string obj,string base returns boolean
    local integer wk=StringHash("W"+base)
    local integer parts
    local integer p=0
    if not HaveSavedString(KKJN_dbf, wk, 0) then
        return KKJN_LoadObjRaw(obj, base)
    endif
    call KKJN_ClearObj(obj)
    if LoadStr(KKJN_dbf, wk, 0)=="" then
        return false
    endif
    set parts=S2I(KKJN_SlotHead(LoadStr(KKJN_dbf, wk, 0)))
    if parts<1 then
        set parts=1
    endif
    set KKJN_resto=""
    loop
        exitwhen p>=parts
        call KKJN_ParseRecs(obj, KKJN_resto+LoadStr(KKJN_dbf, wk, p))
        set p=p+1
    endloop
    set KKJN_resto=""
    return true
endfunction

function KKJN_CargaLe takes integer quantas returns boolean
    local integer n=0
    local integer k=StringHash(KKJN_cg_obj)
    local string lobj0=KKJN_lobj
    local string resto0=KKJN_resto
    local integer lidos0=KKJN_lidos
    local integer espera0=KKJN_espera
    local boolean curto0=KKJN_curto
    set KKJN_lidos=KKJN_cg_lidos
    set KKJN_espera=KKJN_cg_espera
    set KKJN_curto=KKJN_cg_curto
    loop
        exitwhen KKJN_cg_p>=KKJN_cg_parts
        exitwhen quantas>0 and n>=quantas
        if KKJN_cg_p>0 then
            call KKJN_SlotClear()
            call Preloader(KKJN_cg_base+I2S(KKJN_cg_p)+".pld")
        endif
        call SaveStr(KKJN_dbf, StringHash("W"+KKJN_cg_base), KKJN_cg_p, KKJN_SlotTudo())
        set KKJN_lobj=KKJN_cg_obj
        set KKJN_resto=KKJN_cg_resto
        call KKJN_LoadPart()
        set KKJN_cg_resto=KKJN_resto
        set KKJN_cg_p=KKJN_cg_p+1
        set n=n+1
    endloop
    set KKJN_lobj=lobj0
    set KKJN_resto=resto0
    set KKJN_cg_lidos=KKJN_lidos
    set KKJN_cg_espera=KKJN_espera
    set KKJN_cg_curto=KKJN_curto
    set KKJN_lidos=lidos0
    set KKJN_espera=espera0
    set KKJN_curto=curto0
    call KKJN_SlotRestore()
    if KKJN_cg_p<KKJN_cg_parts then
        return false
    endif
    call KKJN_ConfereCarga(KKJN_cg_obj, KKJN_cg_lidos, KKJN_cg_espera, KKJN_cg_curto)
    call SaveBoolean(KKJN_dbf, k, -4, false)
    call SaveStr(KKJN_dbf, k, -5, KKJN_cg_base)
    call SaveBoolean(KKJN_dbf, k, -2, true)
    set KKJN_cg_obj=""
    return true
endfunction

function KKJN_CargaObj takes string obj,string base returns boolean
    local integer k=StringHash(obj)
    if KKJN_cg_obj!="" then
        if KKJN_cg_obj==obj then
            return not KKJN_CargaLe(KKJN_CARGA_POR_TIQUE)
        endif
        call KKJN_CargaLe(0)
    endif
    if not HaveSavedBoolean(KKJN_dbf, k, -3) then
        call SaveBoolean(KKJN_dbf, k, -3, true)
        call KKJN_ClearObj(obj)
        if KKJN_nslots>0 then
            //{{KK_SE:KK_JN_GERACAO}}
            set base=KKJN_GerLe(base)
            //{{KK_FIMSE:KK_JN_GERACAO}}
            call KKJN_SlotClear()
            call Preloader(base+"0.pld")
            if KKJN_SlotGet(0)!="" then
                set KKJN_cg_obj=obj
                set KKJN_cg_base=base
                set KKJN_cg_parts=S2I(KKJN_SlotHead(KKJN_SlotGet(0)))
                if KKJN_cg_parts<1 then
                    set KKJN_cg_parts=1
                endif
                set KKJN_cg_p=0
                set KKJN_cg_resto=""
                set KKJN_cg_lidos=0
                set KKJN_cg_espera=0
                set KKJN_cg_curto=false
                if not KKJN_CargaLe(KKJN_CARGA_POR_TIQUE) then
                    return true
                endif
            else
                call KKJN_SlotRestore()
            endif
        endif
    endif
    return false
endfunction

function KKJN_CargaComeca takes string MapId,string UserId,string SecretKey,string Character returns integer
    local string u
    local string c=Character
    local integer k
    if not KKJN_pronto or UserId==null or UserId=="" then
        return 1
    endif
    set u=KKJN_UKey(UserId)
    if c==null then
        set c=""
    endif
    call SaveStr(KKJN_dbf, KKJN_AKey(u), 0, c)
    set k=StringHash(KKJN_ObjChar(u, c))
    if KKJN_CargaObj(KKJN_ObjChar(u, c), KKJN_BaseChar(u, c)) then
        return KKJN_CARGA_PENDENTE
    endif
    if HaveSavedBoolean(KKJN_dbf, k, -2) then
        return 0
    endif
    //{{KK_SE:KK_JN_INIT_ZERO}}
    return 0
    //{{KK_FIMSE:KK_JN_INIT_ZERO}}
    return 1
endfunction

function KKJN_CargaPasso takes nothing returns integer
    if KKJN_cg_obj=="" then
        return KKJN_CARGA_PENDENTE
    endif
    if not KKJN_CargaLe(KKJN_CARGA_POR_TIQUE) then
        return KKJN_CARGA_PENDENTE
    endif
    return 0
endfunction

function KKJN_LoadOnce takes string obj,string base returns boolean
    local integer k=StringHash(obj)
    local boolean ok
    if KKJN_cg_obj==obj then
        call KKJN_CargaLe(0)
    endif
    if not HaveSavedBoolean(KKJN_dbf, k, -3) then
        call SaveBoolean(KKJN_dbf, k, -3, true)
        set ok=KKJN_LoadObjRaw(obj, base)
        call KKJN_SlotRestore()
        if ok then
            call SaveBoolean(KKJN_dbf, k, -2, true)
        endif
    endif
    return HaveSavedBoolean(KKJN_dbf, k, -2)
endfunction

function KKJN_SaveObj takes string obj,string base returns nothing
    local integer k=StringHash(obj)
    //{{KK_SE:KK_JN_GERACAO}}
    if not KKJN_GerDono(base) then
        call SaveBoolean(KKJN_dbf, k, -2, true)
        call SaveBoolean(KKJN_dbf, k, -3, true)
        return
    endif
    set base=KKJN_GerEscreve(base)
    //{{KK_FIMSE:KK_JN_GERACAO}}
    if not LoadBoolean(KKJN_dbf, k, -4) and LoadStr(KKJN_dbf, k, -5)==base then
        return
    endif
    if LoadBoolean(KKJN_dbf, k, -6) then
        return
    endif
    call KKJN_BuildBlob(obj)
    call KKJN_WriteParts(base)
    //{{KK_SE:KK_JN_GERACAO}}
    call KKJN_GerFecha(KKJN_ger_log)
    //{{KK_FIMSE:KK_JN_GERACAO}}
    call SaveBoolean(KKJN_dbf, k, -2, true)
    call SaveBoolean(KKJN_dbf, k, -3, true)
    call SaveBoolean(KKJN_dbf, k, -4, false)
    call SaveStr(KKJN_dbf, k, -5, base)
endfunction

//{{KK_SE:KK_JN_RELOGIO_SALVO}}
function KKJN_RelogioAgora takes nothing returns integer
    return KKJN_relogio_base+R2I(TimerGetElapsed(KKJN_relogio))
endfunction

function KKJN_RelogioGrava takes nothing returns nothing
    if KKJN_pronto and KKJN_relogio_base>0 then
        call KKJN_SetFieldI("KKJN_relogio", "t", KKJN_RelogioAgora())
        call KKJN_SaveObj("KKJN_relogio", KKJN_PASTA+"relogio_")
    endif
endfunction

function KKJN_RelogioMinimo takes integer t returns nothing
    local integer agora=KKJN_RelogioAgora()
    if KKJN_relogio_base>0 and t>agora then
        set KKJN_relogio_base=KKJN_relogio_base+t-agora
    endif
endfunction

function KKJN_RelogioLe takes nothing returns nothing
    local integer t=0
    if KKJN_LoadOnce("KKJN_relogio", KKJN_PASTA+"relogio_") then
        set t=KKJN_GetI("KKJN_relogio", "t")
    endif
    if t<1767225600 then
        set t=1767225600
    endif
    set KKJN_relogio_base=t-R2I(TimerGetElapsed(KKJN_relogio))
    call TimerStart(KKJN_relogio_grava, 60.0, true, function KKJN_RelogioGrava)
endfunction
//{{KK_FIMSE:KK_JN_RELOGIO_SALVO}}
//{{KK_SE:KK_JN_RELOGIO_DIA}}
function KKJN_RelogioDia takes nothing returns nothing
    local integer t=KKJN_RelogioAgora()
    if t<{{KK_JN_RELOGIO_INICIO}} then
        set t={{KK_JN_RELOGIO_INICIO}}-86400
    endif
    set KKJN_relogio_base=(t/86400+1)*86400-R2I(TimerGetElapsed(KKJN_relogio))
    call KKJN_RelogioGrava()
endfunction
//{{KK_FIMSE:KK_JN_RELOGIO_DIA}}

function KKJN_LoadIndex takes string user returns nothing
    local integer ik=KKJN_IKey(user)
    local string base=KKJN_BaseIndex(user)
    local integer count
    local integer k=0
    local integer g
    local integer part=0
    local string s
    if HaveSavedBoolean(KKJN_dbf, ik, -2) or KKJN_nslots<1 then
        return
    endif
    call SaveBoolean(KKJN_dbf, ik, -2, true)
    call SaveInteger(KKJN_dbf, ik, -1, 0)
    call KKJN_SlotClear()
    call Preloader(base+"0.pld")
    set s=KKJN_SlotGet(0)
    if s!="" and SubString(s, 0, 1)=="#" then
        set count=S2I(SubString(s, 1, StringLength(s)))
        if count<0 then
            set count=0
        endif
        loop
            exitwhen k>=count
            set g=k+1
            if g/KKJN_nslots!=part then
                set part=g/KKJN_nslots
                call KKJN_SlotClear()
                call Preloader(base+I2S(part)+".pld")
            endif
            call SaveStr(KKJN_dbf, ik, k, KKJN_SlotGet(g-part*KKJN_nslots))
            set k=k+1
        endloop
        call SaveInteger(KKJN_dbf, ik, -1, count)
    endif
    call KKJN_SlotRestore()
endfunction

function KKJN_SaveIndex takes string user returns nothing
    local integer ik=KKJN_IKey(user)
    local string base=KKJN_BaseIndex(user)
    local integer count=LoadInteger(KKJN_dbf, ik, -1)
    local integer parts
    local integer p=0
    local integer s
    local integer g
    local string nm
    if KKJN_nslots<1 then
        return
    endif
    set parts=(count+1+KKJN_nslots-1)/KKJN_nslots
    if parts<1 then
        set parts=1
    endif
    loop
        exitwhen p>=parts
        call PreloadGenClear()
        call PreloadGenStart()
        set s=0
        loop
            exitwhen s>=KKJN_nslots
            set g=p*KKJN_nslots+s
            if g==0 then
                call KKJN_WriteSlot(0, "#"+I2S(count))
            elseif g<=count then
                set nm=LoadStr(KKJN_dbf, ik, g-1)
                if nm==null then
                    set nm=""
                endif
                call KKJN_WriteSlot(s, nm)
            endif
            set s=s+1
        endloop
        call PreloadGenEnd(base+I2S(p)+".pld")
        set p=p+1
    endloop
endfunction

function KKJN_IndexAdd takes string user,string name returns nothing
    local integer ik=KKJN_IKey(user)
    local integer count
    local integer i=0
    call KKJN_LoadIndex(user)
    set count=LoadInteger(KKJN_dbf, ik, -1)
    loop
        exitwhen i>=count
        if LoadStr(KKJN_dbf, ik, i)==name then
            return
        endif
        set i=i+1
    endloop
    call SaveStr(KKJN_dbf, ik, count, name)
    call SaveInteger(KKJN_dbf, ik, -1, count+1)
    call KKJN_SaveIndex(user)
endfunction

function KKJN_CopiaPersonagem takes string UserId,string de,string para returns boolean
    local string u
    local integer ik
    local integer i=0
    local boolean ok
    if not KKJN_pronto or UserId==null or UserId=="" or de==null or de=="" or para==null or para=="" or StringHash(de)==StringHash(para) then
        return false
    endif
    set u=KKJN_UKey(UserId)
    set ik=KKJN_IKey(u)
    call KKJN_LoadIndex(u)
    loop
        exitwhen i>=LoadInteger(KKJN_dbf, ik, -1)
        if StringHash(LoadStr(KKJN_dbf, ik, i))==StringHash(para) then
            return false
        endif
        set i=i+1
    endloop
    set ok=KKJN_LeArquivo(KKJN_ObjChar(u, para), KKJN_BaseChar(u, de))
    call KKJN_SlotRestore()
    if not ok then
        call KKJN_ClearObj(KKJN_ObjChar(u, para))
        return false
    endif
    call KKJN_SaveObj(KKJN_ObjChar(u, para), KKJN_BaseChar(u, para))
    call KKJN_IndexAdd(u, para)
    return true
endfunction

function KKJN_TrocaPersonagens takes string UserId,integer a,integer b returns boolean
    local string u
    local integer ik
    local integer n
    local integer i
    local string s
    if not KKJN_pronto or UserId==null or UserId=="" then
        return false
    endif
    set u=KKJN_UKey(UserId)
    set ik=KKJN_IKey(u)
    call KKJN_LoadIndex(u)
    set n=LoadInteger(KKJN_dbf, ik, -1)
    if a<0 or a>=n or b<0 or a==b then
        return false
    endif
    set s=LoadStr(KKJN_dbf, ik, a)
    if b>=n then
        set i=a
        loop
            exitwhen i>=n-1
            call SaveStr(KKJN_dbf, ik, i, LoadStr(KKJN_dbf, ik, i+1))
            set i=i+1
        endloop
        call SaveStr(KKJN_dbf, ik, n-1, s)
    else
        call SaveStr(KKJN_dbf, ik, a, LoadStr(KKJN_dbf, ik, b))
        call SaveStr(KKJN_dbf, ik, b, s)
    endif
    call KKJN_SaveIndex(u)
    return true
endfunction

function KKJN_RenomeiaPersonagem takes string UserId,string de,string para returns boolean
    local string u
    local integer ik
    local integer n
    local integer i=0
    local integer a=-1
    if not KKJN_pronto or UserId==null or UserId=="" or de==null or de=="" or para==null or para=="" or de==para then
        return false
    endif
    set u=KKJN_UKey(UserId)
    set ik=KKJN_IKey(u)
    if StringHash(KKJN_CurChar(u))==StringHash(de) then
        return false
    endif
    call KKJN_LoadIndex(u)
    set n=LoadInteger(KKJN_dbf, ik, -1)
    loop
        exitwhen i>=n
        if LoadStr(KKJN_dbf, ik, i)==de then
            set a=i
        elseif StringHash(LoadStr(KKJN_dbf, ik, i))==StringHash(para) then
            return false
        endif
        set i=i+1
    endloop
    if a<0 then
        return false
    endif
    if StringHash(de)!=StringHash(para) then
        if not KKJN_LeArquivo(KKJN_ObjChar(u, para), KKJN_BaseChar(u, de)) then
            call KKJN_SlotRestore()
            call KKJN_ClearObj(KKJN_ObjChar(u, para))
            return false
        endif
        call KKJN_SlotRestore()
        call KKJN_SaveObj(KKJN_ObjChar(u, para), KKJN_BaseChar(u, para))
        call KKJN_ClearObj(KKJN_ObjChar(u, de))
        call KKJN_SaveObj(KKJN_ObjChar(u, de), KKJN_BaseChar(u, de))
    endif
    call SaveStr(KKJN_dbf, ik, a, para)
    call KKJN_SaveIndex(u)
    return true
endfunction

function KKJN_CriaPersonagem takes string UserId,string nome returns string
    local string u
    local integer ik
    local integer i=0
    local string o
    if not KKJN_pronto or UserId==null or UserId=="" or nome==null or nome=="" then
        return ""
    endif
    set u=KKJN_UKey(UserId)
    set ik=KKJN_IKey(u)
    call KKJN_LoadIndex(u)
    loop
        exitwhen i>=LoadInteger(KKJN_dbf, ik, -1)
        if LoadStr(KKJN_dbf, ik, i)==nome then
            return ""
        endif
        set i=i+1
    endloop
    set o=KKJN_ObjChar(u, nome)
    call KKJN_ClearObj(o)
    call SaveBoolean(KKJN_dbf, StringHash(o), -2, true)
    call SaveBoolean(KKJN_dbf, StringHash(o), -3, true)
    return o
endfunction

function KKJN_SalvaPersonagem takes string UserId,string nome returns boolean
    local string u
    if not KKJN_pronto or UserId==null or UserId=="" or nome==null or nome=="" then
        return false
    endif
    set u=KKJN_UKey(UserId)
    call KKJN_SaveObj(KKJN_ObjChar(u, nome), KKJN_BaseChar(u, nome))
    call KKJN_IndexAdd(u, nome)
    return true
endfunction

function KKJN_CurChar takes string user returns string
    local string c
    if not HaveSavedString(KKJN_dbf, KKJN_AKey(user), 0) then
        return ""
    endif
    set c=LoadStr(KKJN_dbf, KKJN_AKey(user), 0)
    if c==null then
        return ""
    endif
    return c
endfunction

function KKJN_ApagaPersonagem takes string UserId,string nome returns boolean
    local string u
    local integer ik
    local integer n
    local integer i=0
    local integer a=-1
    if not KKJN_pronto or UserId==null or UserId=="" or nome==null or nome=="" then
        return false
    endif
    set u=KKJN_UKey(UserId)
    set ik=KKJN_IKey(u)
    if StringHash(KKJN_CurChar(u))==StringHash(nome) then
        return false
    endif
    call KKJN_LoadIndex(u)
    set n=LoadInteger(KKJN_dbf, ik, -1)
    loop
        exitwhen i>=n or a>=0
        if StringHash(LoadStr(KKJN_dbf, ik, i))==StringHash(nome) then
            set a=i
        endif
        set i=i+1
    endloop
    if a<0 then
        return false
    endif
    call KKJN_ClearObj(KKJN_ObjChar(u, nome))
    call KKJN_SaveObj(KKJN_ObjChar(u, nome), KKJN_BaseChar(u, nome))
    set i=a
    loop
        exitwhen i>=n-1
        call SaveStr(KKJN_dbf, ik, i, LoadStr(KKJN_dbf, ik, i+1))
        set i=i+1
    endloop
    call RemoveSavedString(KKJN_dbf, ik, n-1)
    call SaveInteger(KKJN_dbf, ik, -1, n-1)
    call KKJN_SaveIndex(u)
    return true
endfunction

function KKJN_CurNs takes string user returns string
    local string c=LoadStr(KKJN_dbf, KKJN_AKey(user), 2)
    if c==null then
        return ""
    endif
    return c
endfunction

function KKJN_CharObj takes string UserId returns string
    local string u
    local string c
    if not KKJN_pronto or UserId==null or UserId=="" then
        return ""
    endif
    set u=KKJN_UKey(UserId)
    set c=KKJN_CurChar(u)
    if c=="" then
        return ""
    endif
    return KKJN_ObjChar(u, c)
endfunction

function KKJN_UserObj takes string UserId returns string
    local string u
    if not KKJN_pronto or UserId==null or UserId=="" then
        return ""
    endif
    set u=KKJN_UKey(UserId)
    return KKJN_ObjUser(u, KKJN_CurNs(u))
endfunction

function KKJN_LevaBuffer takes string de,string para returns nothing
    local integer fk=StringHash("F"+de)
    local integer vk=StringHash(de)
    local integer rk=StringHash("R"+de)
    local integer n
    local integer i=0
    local integer h
    local integer tipo
    local string fld
    local string rec
    local boolean lit
    if KKJN_cg_obj==de or KKJN_cg_obj==para then
        call KKJN_CargaLe(0)
    endif
    call KKJN_ClearObj(para)
    set n=LoadInteger(KKJN_dbf, fk, -1)
    loop
        exitwhen i>=n
        set fld=LoadStr(KKJN_dbf, fk, i)
        if fld!=null and fld!="" then
            set h=StringHash(fld)
            set tipo=LoadInteger(KKJN_dbt, vk, h)
            set rec=""
            set lit=false
            if HaveSavedString(KKJN_dbf, rk, h) then
                set rec=LoadStr(KKJN_dbf, rk, h)
                set lit=LoadBoolean(KKJN_dbf, rk, h)
            endif
            if tipo==1 then
                call KKJN_PoeCampo(para, fld, 1, LoadStr(KKJN_db, vk, h), 0, rec, lit)
            else
                call KKJN_PoeCampo(para, fld, 0, "", LoadInteger(KKJN_db, vk, h), rec, lit)
            endif
        endif
        set i=i+1
    endloop
endfunction

function JNObjectCharacterInit takes string MapId,string UserId,string SecretKey,string Character returns integer
    local string u
    local string c=Character
    if not KKJN_pronto or UserId==null or UserId=="" then
        return 1
    endif
    set u=KKJN_UKey(UserId)
    if c==null then
        set c=""
    endif
    call SaveStr(KKJN_dbf, KKJN_AKey(u), 0, c)
    if KKJN_LoadOnce(KKJN_ObjChar(u, c), KKJN_BaseChar(u, c)) then
        return 0
    endif
    //{{KK_SE:KK_JN_INIT_ZERO}}
    return 0
    //{{KK_FIMSE:KK_JN_INIT_ZERO}}
    return 1
endfunction

function JNObjectCharacterSave takes string MapId,string UserId,string SecretKey,string Character returns string
    local string u
    local string c=Character
    local string p
    if not KKJN_pronto or UserId==null or UserId=="" then
        return ""
    endif
    set u=KKJN_UKey(UserId)
    if c==null then
        set c=""
    endif
    set p=KKJN_CurChar(u)
    if p!="" and StringHash(KKJN_ObjChar(u, p))!=StringHash(KKJN_ObjChar(u, c)) then
        call KKJN_LevaBuffer(KKJN_ObjChar(u, p), KKJN_ObjChar(u, c))
    endif
    call SaveStr(KKJN_dbf, KKJN_AKey(u), 0, c)
    call KKJN_SaveObj(KKJN_ObjChar(u, c), KKJN_BaseChar(u, c))
    if c!="" then
        call KKJN_IndexAdd(u, c)
    endif
    return KKJN_SALVO
endfunction

function JNObjectCharacterUseEndGameSave takes string MapId,string UserId,string SecretKey,string Character returns nothing
    call JNObjectCharacterSave(MapId, UserId, SecretKey, Character)
endfunction

function JNObjectCharacterSetInt takes string UserId,string Field,integer Value returns nothing
    local string o=KKJN_CharObj(UserId)
    if o!="" and Field!=null and Field!="" then
        call KKJN_SetFieldI(o, Field, Value)
    endif
endfunction

function JNObjectCharacterGetInt takes string UserId,string Field returns integer
    local string o=KKJN_CharObj(UserId)
    if o=="" or Field==null or Field=="" then
        return 0
    endif
    //{{KK_SE:KK_JN_BASE}}
    if KKJN_nbase>0 then
        return KKJN_Base(Field, KKJN_GetI(o, Field))
    endif
    //{{KK_FIMSE:KK_JN_BASE}}
    return KKJN_GetI(o, Field)
endfunction

function JNObjectCharacterSetString takes string UserId,string Field,string Value returns nothing
    local string o=KKJN_CharObj(UserId)
    if Value==null then
        set Value=""
    endif
    if o!="" and Field!=null and Field!="" then
        call KKJN_SetFieldS(o, Field, Value)
    endif
endfunction

function JNObjectCharacterGetString takes string UserId,string Field returns string
    local string o=KKJN_CharObj(UserId)
    if o=="" or Field==null or Field=="" then
        return ""
    endif
    return KKJN_GetS(o, Field)
endfunction

function JNObjectCharacterSetReal takes string UserId,string Field,real Value returns nothing
    call JNObjectCharacterSetString(UserId, Field, R2S(Value))
endfunction

function JNObjectCharacterGetReal takes string UserId,string Field returns real
    return S2R(JNObjectCharacterGetString(UserId, Field))
endfunction

function JNObjectCharacterSetBoolean takes string UserId,string Field,boolean Value returns nothing
    if Value then
        call JNObjectCharacterSetInt(UserId, Field, 1)
    else
        call JNObjectCharacterSetInt(UserId, Field, 0)
    endif
endfunction

function JNObjectCharacterGetBoolean takes string UserId,string Field returns boolean
    return JNObjectCharacterGetInt(UserId, Field)!=0
endfunction

function JNObjectCharacterRemoveField takes string Userid,string Field returns nothing
    local string o=KKJN_CharObj(Userid)
    if o!="" and Field!=null and Field!="" then
        call KKJN_RemoveField(o, Field)
    endif
endfunction

function JNObjectCharacterClearField takes string UserId returns nothing
    local string o=KKJN_CharObj(UserId)
    if o!="" then
        call KKJN_ClearObj(o)
    endif
endfunction

function JNObjectCharacterResetCharacter takes string UserId returns nothing
    local string u
    local string o
    if not KKJN_pronto or UserId==null or UserId=="" then
        return
    endif
    set u=KKJN_UKey(UserId)
    set o=KKJN_ObjChar(u, KKJN_CurChar(u))
    if KKJN_cg_obj==o then
        set KKJN_cg_obj=""
    endif
    call KKJN_ClearObj(o)
    call RemoveSavedBoolean(KKJN_dbf, StringHash(o), -2)
    call RemoveSavedBoolean(KKJN_dbf, StringHash(o), -3)
    call SaveStr(KKJN_dbf, KKJN_AKey(u), 0, "")
endfunction

function JNObjectCharacterGetCharacterCount takes string MapId,string UserId,string SecretKey returns integer
    if not KKJN_pronto or UserId==null or UserId=="" then
        return 0
    endif
    call KKJN_LoadIndex(KKJN_UKey(UserId))
    return LoadInteger(KKJN_dbf, KKJN_IKey(KKJN_UKey(UserId)), -1)
endfunction

function JNObjectCharacterGetCharacterNameByIndex takes string UserId,integer Index returns string
    local string u
    local string s
    if not KKJN_pronto or UserId==null or UserId=="" or Index<0 then
        return ""
    endif
    set u=KKJN_UKey(UserId)
    call KKJN_LoadIndex(u)
    if Index>=LoadInteger(KKJN_dbf, KKJN_IKey(u), -1) then
        return ""
    endif
    set s=LoadStr(KKJN_dbf, KKJN_IKey(u), Index)
    if s==null then
        return ""
    endif
    return s
endfunction

function JNObjectCharacterServerConnectCheck takes nothing returns boolean
    return true
endfunction

function JNObjectCharacterSendGlobalMessage takes string message returns nothing
endfunction

function JNObjectCharacterPopGlobalMessage takes nothing returns string
    return ""
endfunction

function JNRPGGetCharacterCount takes string MapId,string UserId,string SecretKey returns integer
    return JNObjectCharacterGetCharacterCount(MapId, UserId, SecretKey)
endfunction

function JNRPGGetCharacterNameByIndex takes string UserId,integer Index returns string
    return JNObjectCharacterGetCharacterNameByIndex(UserId, Index)
endfunction

function JNObjectUserInit takes string MapId,string Userid,string SecretKey,string Character returns integer
    local string u
    local string ns=Character
    if not KKJN_pronto or Userid==null or Userid=="" then
        return 1
    endif
    set u=KKJN_UKey(Userid)
    if ns==null then
        set ns=""
    endif
    call SaveStr(KKJN_dbf, KKJN_AKey(u), 2, ns)
    if KKJN_LoadOnce(KKJN_ObjUser(u, ns), KKJN_BaseUser(u, ns)) then
        return 0
    endif
    if LoadBoolean(KKJN_dbf, StringHash(KKJN_ObjUser(u, ns)), -6) then
        return 2
    endif
    //{{KK_SE:KK_JN_INIT_ZERO}}
    return 0
    //{{KK_FIMSE:KK_JN_INIT_ZERO}}
    return 1
endfunction

function KKJN_CargaComecaUsuario takes string MapId,string UserId,string SecretKey,string Character returns integer
    local string u
    local string ns=Character
    if not KKJN_pronto or UserId==null or UserId=="" then
        return 1
    endif
    set u=KKJN_UKey(UserId)
    if ns==null then
        set ns=""
    endif
    call SaveStr(KKJN_dbf, KKJN_AKey(u), 2, ns)
    if KKJN_CargaObj(KKJN_ObjUser(u, ns), KKJN_BaseUser(u, ns)) then
        return KKJN_CARGA_PENDENTE
    endif
    return JNObjectUserInit(MapId, UserId, SecretKey, Character)
endfunction

//{{KK_SE:KK_JN_INIT2}}
function JNObjectUserInit2 takes string MapId,string Userid,string SecretKey,string Character returns integer
    return JNObjectUserInit(MapId, Userid, SecretKey, Character)
endfunction
//{{KK_FIMSE:KK_JN_INIT2}}

function JNObjectUserSave takes string MapId,string UserId,string SecretKey,string Character returns string
    local string u
    local string ns=Character
    if not KKJN_pronto or UserId==null or UserId=="" then
        return ""
    endif
    set u=KKJN_UKey(UserId)
    if ns==null then
        set ns=""
    endif
    call SaveStr(KKJN_dbf, KKJN_AKey(u), 2, ns)
    call KKJN_SaveObj(KKJN_ObjUser(u, ns), KKJN_BaseUser(u, ns))
    //{{KK_SE:KK_JN_RELOGIO_SALVO}}
    call KKJN_RelogioGrava()
    //{{KK_FIMSE:KK_JN_RELOGIO_SALVO}}
    return KKJN_SALVO
endfunction

function JNObjectUserUseEndGameSave takes string MapId,string UserId,string SecretKey,string Character returns nothing
    call JNObjectUserSave(MapId, UserId, SecretKey, Character)
endfunction

function JNObjectUserSetInt takes string UserId,string Field,integer Value returns nothing
    local string o=KKJN_UserObj(UserId)
    if o!="" and Field!=null and Field!="" then
        call KKJN_SetFieldI(o, Field, Value)
    endif
endfunction

function JNObjectUserGetInt takes string UserId,string Field returns integer
    local string o=KKJN_UserObj(UserId)
    if o=="" or Field==null or Field=="" then
        return 0
    endif
    //{{KK_SE:KK_JN_BASE}}
    if KKJN_nbase>0 then
        return KKJN_Base(Field, KKJN_GetI(o, Field))
    endif
    //{{KK_FIMSE:KK_JN_BASE}}
    return KKJN_GetI(o, Field)
endfunction

function JNObjectUserSetString takes string UserId,string Field,string Value returns nothing
    local string o=KKJN_UserObj(UserId)
    if Value==null then
        set Value=""
    endif
    if o!="" and Field!=null and Field!="" then
        call KKJN_SetFieldS(o, Field, Value)
    endif
endfunction

function JNObjectUserGetString takes string UserId,string Field returns string
    local string o=KKJN_UserObj(UserId)
    if o=="" or Field==null or Field=="" then
        return ""
    endif
    return KKJN_GetS(o, Field)
endfunction

function JNObjectUserSetReal takes string UserId,string Field,real Value returns nothing
    call JNObjectUserSetString(UserId, Field, R2S(Value))
endfunction

function JNObjectUserGetReal takes string UserId,string Field returns real
    return S2R(JNObjectUserGetString(UserId, Field))
endfunction

function JNObjectUserSetBoolean takes string UserId,string Field,boolean Value returns nothing
    if Value then
        call JNObjectUserSetInt(UserId, Field, 1)
    else
        call JNObjectUserSetInt(UserId, Field, 0)
    endif
endfunction

function JNObjectUserGetBoolean takes string UserId,string Field returns boolean
    return JNObjectUserGetInt(UserId, Field)!=0
endfunction

function JNObjectUserRemoveField takes string UserId,string Field returns nothing
    local string o=KKJN_UserObj(UserId)
    if o!="" and Field!=null and Field!="" then
        call KKJN_RemoveField(o, Field)
    endif
endfunction

function JNObjectUserClearField takes string UserId returns nothing
    local string o=KKJN_UserObj(UserId)
    if o!="" then
        call KKJN_ClearObj(o)
    endif
endfunction

function JNObjectUserResetCharacter takes string UserId returns nothing
    local string u
    local string o
    if not KKJN_pronto or UserId==null or UserId=="" then
        return
    endif
    set u=KKJN_UKey(UserId)
    set o=KKJN_ObjUser(u, KKJN_CurNs(u))
    if KKJN_cg_obj==o then
        set KKJN_cg_obj=""
    endif
    call KKJN_ClearObj(o)
    call RemoveSavedBoolean(KKJN_dbf, StringHash(o), -2)
    call RemoveSavedBoolean(KKJN_dbf, StringHash(o), -3)
endfunction

function JNObjectMapInit takes string MapId,string SecretKey returns integer
    return 0
endfunction

function JNObjectMapGetInt takes string Field returns integer
    if not KKJN_pronto or Field==null then
        return 0
    endif
    return KKJN_GetI("map", Field)
endfunction

function JNObjectMapGetReal takes string Field returns real
    if not KKJN_pronto or Field==null then
        return 0.0
    endif
    return S2R(KKJN_GetS("map", Field))
endfunction

function JNObjectMapGetString takes string Field returns string
    if not KKJN_pronto or Field==null then
        return ""
    endif
    return KKJN_GetS("map", Field)
endfunction

function JNObjectScoreInit takes string MapId,string SecretKey,string UserId,string Character returns integer
    return 0
endfunction

function JNObjectScoreGet takes string UserId,string Field returns integer
    if not KKJN_pronto or UserId==null or Field==null then
        return 0
    endif
    return KKJN_GetI("s|"+KKJN_UKey(UserId), Field)
endfunction

function JNObjectScoreSet takes string UserId,string Field,integer Value returns nothing
    if KKJN_pronto and UserId!=null and Field!=null and Field!="" then
        call KKJN_SetFieldI("s|"+KKJN_UKey(UserId), Field, Value)
    endif
endfunction

function JNObjectScoreAdd takes string UserId,string Field,integer Value returns nothing
    call JNObjectScoreSet(UserId, Field, JNObjectScoreGet(UserId, Field)+Value)
endfunction

function JNObjectScoreSave takes string MapId,string SecretKey,string UserId,string Character returns string
    return KKJN_SALVO
endfunction

function KKJN_DiaKey takes string user,string ch,string typ returns integer
    if ch==null then
        set ch=""
    endif
    if typ==null then
        set typ=""
    endif
    return StringHash("d|"+KKJN_UKey(user)+"|"+ch+"|"+typ)
endfunction

function JNDailyCheckToday takes string MapId,string UserId,string SecretKey,string Character,string DailyType returns string
    if not KKJN_pronto or UserId==null or UserId=="" then
        return ""
    endif
    //{{KK_SE:KK_JN_DIARIO_LIVRE}}
    if HaveSavedBoolean(KKJN_db, KKJN_DiaKey(UserId, Character, DailyType), 1) then
        return ""
    endif
    return KKJN_DIARIO
    //{{KK_FIMSE:KK_JN_DIARIO_LIVRE}}
    if HaveSavedBoolean(KKJN_db, KKJN_DiaKey(UserId, Character, DailyType), 1) then
        return KKJN_DIARIO
    endif
    return ""
endfunction

function JNDailySave takes string MapId,string UserId,string SecretKey,string Character,string DailyType returns string
    if KKJN_pronto and UserId!=null and UserId!="" then
        call SaveBoolean(KKJN_db, KKJN_DiaKey(UserId, Character, DailyType), 1, true)
    endif
    return ""
endfunction

function KKJN_IsCont takes string b returns boolean
    return KKJN_pronto and HaveSavedBoolean(KKJN_cont, 0, StringHash(KKJN_C2+b))
endfunction

function KKJN_CharLen takes string s returns integer
    local integer n=StringLength(s)
    local integer i=0
    local integer c=0
    loop
        exitwhen i>=n
        if not KKJN_IsCont(SubString(s, i, i+1)) then
            set c=c+1
        endif
        set i=i+1
    endloop
    return c
endfunction

function KKJN_CharToByte takes string s,integer ci returns integer
    local integer n=StringLength(s)
    local integer i=0
    local integer c=0
    if ci<=0 then
        return 0
    endif
    loop
        exitwhen i>=n
        if not KKJN_IsCont(SubString(s, i, i+1)) then
            if c==ci then
                return i
            endif
            set c=c+1
        endif
        set i=i+1
    endloop
    return n
endfunction

function KKJN_ByteToChar takes string s,integer bi returns integer
    local integer n=StringLength(s)
    local integer i=0
    local integer c=0
    loop
        exitwhen i>=bi or i>=n
        if not KKJN_IsCont(SubString(s, i, i+1)) then
            set c=c+1
        endif
        set i=i+1
    endloop
    return c
endfunction

function JNStringLength takes string str returns integer
    if str==null then
        return 0
    endif
    return KKJN_CharLen(str)
endfunction

function JNStringPos takes string str,string sub returns integer
    local integer b
    if str==null or sub==null then
        return -1
    endif
    set b=KKJN_PosB(str, sub, 0)
    if b<0 then
        return -1
    endif
    return KKJN_ByteToChar(str, b)
endfunction

function JNStringSub takes string str,integer start,integer length returns string
    local integer b0
    if str==null or length==0 then
        return ""
    endif
    if start<0 then
        set length=length+start
        set start=0
    endif
    set b0=KKJN_CharToByte(str, start)
    if b0>=StringLength(str) then
        return ""
    endif
    if length<0 then
        return SubString(str, b0, StringLength(str))
    endif
    return SubString(str, b0, KKJN_CharToByte(str, start+length))
endfunction

function JNStringSplit takes string str,string sub,integer index returns string
    local integer j
    local integer n
    local integer m
    local integer i=0
    local integer k=0
    local integer p
    if str==null or sub==null or index<0 then
        return ""
    endif
    set n=StringLength(str)
    set m=StringLength(sub)
    if m<=0 then
        if index==0 then
            return str
        endif
        return ""
    endif
    //{{KK_SE:KK_JN_REGEX}}
    if KKJN_MAcha(8+8*index, str, sub, "") then
        return KKJN_mr[KKJN_mv]
    endif
    //{{KK_FIMSE:KK_JN_REGEX}}
    set j=StringHash(str)
    set j=j-(j/64)*64
    if j<0 then
        set j=j+64
    endif
    if KKJN_sp_k1[j]>0 and index>=KKJN_sp_k1[j] and str==KKJN_sp_s[j] and sub==KKJN_sp_sub[j] then
        set k=KKJN_sp_k1[j]
        set i=KKJN_sp_i[j]
    endif
    loop
        set p=KKJN_PosB(str, sub, i)
        if p<0 then
            set KKJN_sp_k1[j]=0
            if k==index then
                //{{KK_SE:KK_JN_REGEX}}
                return KKJN_MPoe(8+8*index, str, sub, "", SubString(str, i, n), 0)
                //{{KK_FIMSE:KK_JN_REGEX}}
                return SubString(str, i, n)
            endif
            //{{KK_SE:KK_JN_REGEX}}
            return KKJN_MPoe(8+8*index, str, sub, "", "", 0)
            //{{KK_FIMSE:KK_JN_REGEX}}
            return ""
        endif
        if k==index then
            set KKJN_sp_s[j]=str
            set KKJN_sp_sub[j]=sub
            set KKJN_sp_k1[j]=k+1
            set KKJN_sp_i[j]=p+m
            //{{KK_SE:KK_JN_REGEX}}
            return KKJN_MPoe(8+8*index, str, sub, "", SubString(str, i, p), 0)
            //{{KK_FIMSE:KK_JN_REGEX}}
            return SubString(str, i, p)
        endif
        set k=k+1
        set i=p+m
    endloop
    return ""
endfunction

//{{KK_SE:KK_JN_REGEX}}
function KKRX_Cod takes string ch returns integer
    local integer v
    if StringLength(ch)!=1 then
        return 256
    endif
    set v=DB_ord(ch)
    if v>=0 then
        return v
    elseif ch=="\t" then
        return 9
    elseif ch=="\n" then
        return 10
    elseif ch=="\r" then
        return 13
    endif
    return 256
endfunction

function KKRX_Txt takes integer v returns string
    if v==9 then
        return "\t"
    elseif v==10 then
        return "\n"
    elseif v==13 then
        return "\r"
    endif
    return DB_chr(v)
endfunction

function KKRX_Hex takes string c returns integer
    local integer i=0
    loop
        exitwhen i>=16
        if SubString("0123456789abcdef", i, i+1)==c or SubString("0123456789ABCDEF", i, i+1)==c then
            return i
        endif
        set i=i+1
    endloop
    return -1
endfunction

function KKRX_PCar takes nothing returns string
    local integer j=KKRX_pp+1
    loop
        exitwhen j>=KKRX_pn
        exitwhen not KKJN_IsCont(SubString(KKRX_pat, j, j+1))
        set j=j+1
    endloop
    return SubString(KKRX_pat, KKRX_pp, j)
endfunction

function KKRX_Poe takes integer i,integer op,integer a,integer b,integer d,string s returns nothing
    set KKRX_op[i]=op
    set KKRX_a[i]=a
    set KKRX_b[i]=b
    set KKRX_d[i]=d
    set KKRX_s[i]=s
endfunction

function KKRX_Emite takes integer op,integer a,integer b,integer d,string s returns integer
    if KKRX_top>=KKRX_CODIGO then
        set KKRX_erro=true
        return KKRX_CODIGO-1
    endif
    call KKRX_Poe(KKRX_top, op, a, b, d, s)
    set KKRX_top=KKRX_top+1
    return KKRX_top-1
endfunction

function KKRX_Copia takes integer de,integer para returns nothing
    set KKRX_op[para]=KKRX_op[de]
    set KKRX_a[para]=KKRX_a[de]
    set KKRX_b[para]=KKRX_b[de]
    set KKRX_d[para]=KKRX_d[de]
    set KKRX_s[para]=KKRX_s[de]
endfunction

function KKRX_Abre takes integer em,integer k returns nothing
    local integer i=KKRX_top-1
    if KKRX_top+k>KKRX_CODIGO then
        set KKRX_erro=true
        return
    endif
    loop
        exitwhen i<em
        call KKRX_Copia(i, i+k)
        set i=i-1
    endloop
    set KKRX_top=KKRX_top+k
endfunction

function KKRX_Fecha takes integer i returns nothing
    loop
        exitwhen i>=KKRX_top-1
        call KKRX_Copia(i+1, i)
        set i=i+1
    endloop
    set KKRX_top=KKRX_top-1
endfunction

function KKRX_Gira takes integer seq,integer ini returns nothing
    local integer L=KKRX_top-ini
    local integer i=0
    if ini<=seq or L<=0 then
        return
    endif
    loop
        exitwhen i>=L
        call KKRX_Copia(ini+i, KKRX_top+i)
        set i=i+1
    endloop
    set i=ini-1
    loop
        exitwhen i<seq
        call KKRX_Copia(i, i+L)
        set i=i-1
    endloop
    set i=0
    loop
        exitwhen i>=L
        call KKRX_Copia(KKRX_top+i, seq+i)
        set i=i+1
    endloop
endfunction

function KKRX_Nulo takes integer ini,integer fim returns boolean
    local integer n=0
    local integer pc
    local integer op
    set KKRX_carimbo=KKRX_carimbo+1
    set KKRX_wl[0]=ini
    set n=1
    loop
        exitwhen n<=0
        set n=n-1
        set pc=KKRX_wl[n]
        if pc==fim then
            return true
        endif
        if pc>=ini and pc<fim and KKRX_vis[pc]!=KKRX_carimbo and n<KKRX_CODIGO-2 then
            set KKRX_vis[pc]=KKRX_carimbo
            set op=KKRX_op[pc]
            if op==4 then
                set KKRX_wl[n]=pc+KKRX_a[pc]
                set KKRX_wl[n+1]=pc+KKRX_b[pc]
                set n=n+2
            elseif op==5 then
                set KKRX_wl[n]=pc+KKRX_a[pc]
                set n=n+1
            elseif op==8 or op==12 then
                set KKRX_wl[n]=pc+KKRX_b[pc]
                set n=n+1
                if op==12 then
                    set KKRX_wl[n]=pc+1
                    set n=n+1
                endif
            elseif op==6 or op==7 or op==10 or op==11 then
                set KKRX_wl[n]=pc+1
                set n=n+1
            endif
        endif
    endloop
    return false
endfunction

function KKRX_Quant takes integer ini,integer tipo,boolean guloso returns nothing
    local integer L=KKRX_top-ini
    local integer pc
    local integer k
    if tipo!=3 and KKRX_Nulo(ini, KKRX_top) then
        if KKRX_nl>=500 then
            set KKRX_erro=true
            return
        endif
        set k=KKRX_nl
        set KKRX_nl=KKRX_nl+1
        if tipo==1 then
            call KKRX_Abre(ini, 2)
            if KKRX_erro then
                return
            endif
            call KKRX_Poe(ini, 4, 1, L+4, 0, "")
            call KKRX_Poe(ini+1, 11, k, 0, 0, "")
            call KKRX_Emite(12, k, 2, 0, "")
            call KKRX_Emite(5, 0-(L+3), 0, 0, "")
            if not guloso then
                set KKRX_a[ini]=L+4
                set KKRX_b[ini]=1
            endif
        else
            call KKRX_Abre(ini, 1)
            if KKRX_erro then
                return
            endif
            call KKRX_Poe(ini, 11, k, 0, 0, "")
            call KKRX_Emite(12, k, 2, 0, "")
            set pc=KKRX_Emite(4, 0-(L+2), 1, 0, "")
            if not guloso then
                set KKRX_a[pc]=1
                set KKRX_b[pc]=0-(L+2)
            endif
        endif
        return
    endif
    if tipo==2 then
        set pc=KKRX_Emite(4, 0-L, 1, 0, "")
        if not guloso then
            set KKRX_a[pc]=1
            set KKRX_b[pc]=0-L
        endif
        return
    endif
    call KKRX_Abre(ini, 1)
    if KKRX_erro then
        return
    endif
    if tipo==1 then
        call KKRX_Poe(ini, 4, 1, L+2, 0, "")
        call KKRX_Emite(5, 0-(L+1), 0, 0, "")
    else
        call KKRX_Poe(ini, 4, 1, L+1, 0, "")
    endif
    if not guloso then
        set KKRX_a[ini]=KKRX_b[ini]
        set KKRX_b[ini]=1
    endif
endfunction

function KKRX_Cola takes integer L returns nothing
    local integer i=0
    if KKRX_top+L>KKRX_CODIGO then
        set KKRX_erro=true
        return
    endif
    loop
        exitwhen i>=L
        call KKRX_Copia(KKRX_GUARDA+i, KKRX_top+i)
        set i=i+1
    endloop
    set KKRX_top=KKRX_top+L
endfunction

function KKRX_Repete takes integer ini,integer m,integer n,boolean guloso returns nothing
    local integer L=KKRX_top-ini
    local integer i=0
    local integer s
    if m>100 or n>100 or (n>=0 and n<m) then
        set KKRX_erro=true
        return
    endif
    loop
        exitwhen i>=L
        call KKRX_Copia(ini+i, KKRX_GUARDA+i)
        set i=i+1
    endloop
    set KKRX_top=ini
    set i=0
    loop
        exitwhen i>=m or KKRX_erro
        call KKRX_Cola(L)
        set i=i+1
    endloop
    if n<0 then
        set s=KKRX_top
        call KKRX_Cola(L)
        call KKRX_Quant(s, 1, guloso)
        return
    endif
    loop
        exitwhen i>=n or KKRX_erro
        set s=KKRX_top
        call KKRX_Cola(L)
        call KKRX_Quant(s, 3, guloso)
        set i=i+1
    endloop
endfunction

function KKRX_Item takes integer lo,integer hi,string ls returns nothing
    if KKRX_nr>=2000 then
        set KKRX_erro=true
        return
    endif
    set KKRX_lo[KKRX_nr]=lo
    set KKRX_hi[KKRX_nr]=hi
    set KKRX_ls[KKRX_nr]=ls
    set KKRX_nr=KKRX_nr+1
endfunction

function KKRX_Atalho takes string c returns nothing
    if c=="d" then
        call KKRX_Item(48, 57, "")
    elseif c=="w" then
        call KKRX_Item(48, 57, "")
        call KKRX_Item(65, 90, "")
        call KKRX_Item(97, 122, "")
        call KKRX_Item(95, 95, "")
        call KKRX_Item(256, 256, "")
    else
        call KKRX_Item(9, 13, "")
        call KKRX_Item(32, 32, "")
    endif
endfunction

function KKRX_Esc takes nothing returns integer
    local string c=SubString(KKRX_pat, KKRX_pp, KKRX_pp+1)
    local integer v
    local integer w
    set KKRX_et=""
    set KKRX_en=false
    if KKRX_pp>=KKRX_pn then
        set KKRX_erro=true
        return 0
    endif
    set KKRX_pp=KKRX_pp+1
    if c=="d" or c=="w" or c=="s" then
        call KKRX_Atalho(c)
        return -2
    elseif c=="D" or c=="W" or c=="S" then
        call KKRX_Atalho(StringCase(c, false))
        set KKRX_en=true
        return -2
    elseif c=="b" then
        return -3
    elseif c=="B" then
        return -4
    elseif c=="t" then
        set KKRX_et="\t"
        return 9
    elseif c=="n" then
        set KKRX_et="\n"
        return 10
    elseif c=="r" then
        set KKRX_et="\r"
        return 13
    elseif c=="f" then
        return 12
    elseif c=="v" then
        return 11
    elseif c=="e" then
        return 27
    elseif c=="x" then
        set v=KKRX_Hex(SubString(KKRX_pat, KKRX_pp, KKRX_pp+1))
        set w=KKRX_Hex(SubString(KKRX_pat, KKRX_pp+1, KKRX_pp+2))
        if v<0 or w<0 then
            set KKRX_erro=true
            return 0
        endif
        set KKRX_pp=KKRX_pp+2
        set v=v*16+w
        set KKRX_et=KKRX_Txt(v)
        return v
    endif
    set v=KKRX_Hex(c)
    if (v>=0 and v<=9) or c=="u" or c=="p" or c=="P" or c=="k" or c=="A" or c=="Z" or c=="z" or c=="G" or c=="c" then
        set KKRX_erro=true
        return 0
    endif
    set KKRX_pp=KKRX_pp-1
    set KKRX_et=KKRX_PCar()
    set KKRX_pp=KKRX_pp+StringLength(KKRX_et)
    return KKRX_Cod(KKRX_et)
endfunction

function KKRX_Classe takes integer d returns nothing
    local integer ini=KKRX_nr
    local boolean neg=false
    local boolean primeiro=true
    local boolean atalho
    local string c
    local string t
    local integer v
    local integer w
    set KKRX_pp=KKRX_pp+1
    if SubString(KKRX_pat, KKRX_pp, KKRX_pp+1)=="^" then
        set neg=true
        set KKRX_pp=KKRX_pp+1
    endif
    loop
        if KKRX_pp>=KKRX_pn or KKRX_erro then
            set KKRX_erro=true
            return
        endif
        set c=SubString(KKRX_pat, KKRX_pp, KKRX_pp+1)
        exitwhen c=="]" and not primeiro
        set primeiro=false
        set atalho=false
        if c=="\\" then
            set KKRX_pp=KKRX_pp+1
            set v=KKRX_Esc()
            if v==-2 then
                set atalho=true
                if KKRX_en then
                    set KKRX_erro=true
                endif
            elseif v==-3 then
                set v=8
            elseif v==-4 then
                set KKRX_erro=true
            endif
            set t=KKRX_et
        else
            set t=KKRX_PCar()
            set KKRX_pp=KKRX_pp+StringLength(t)
            set v=KKRX_Cod(t)
        endif
        if not atalho then
            if SubString(KKRX_pat, KKRX_pp, KKRX_pp+1)=="-" and KKRX_pp+1<KKRX_pn and SubString(KKRX_pat, KKRX_pp+1, KKRX_pp+2)!="]" then
                set KKRX_pp=KKRX_pp+1
                set c=SubString(KKRX_pat, KKRX_pp, KKRX_pp+1)
                if c=="\\" then
                    set KKRX_pp=KKRX_pp+1
                    set w=KKRX_Esc()
                elseif c=="[" then
                    set w=-1
                else
                    set c=KKRX_PCar()
                    set KKRX_pp=KKRX_pp+StringLength(c)
                    set w=KKRX_Cod(c)
                endif
                if v<0 or w<0 or v>=256 or w>=256 or w<v then
                    set KKRX_erro=true
                else
                    call KKRX_Item(v, w, "")
                endif
            elseif t!="" then
                call KKRX_Item(-2, -2, t)
            else
                call KKRX_Item(v, v, "")
            endif
        endif
    endloop
    set KKRX_pp=KKRX_pp+1
    if neg then
        set t="n"
    else
        set t=""
    endif
    call KKRX_Emite(3, ini, KKRX_nr-ini, d, t)
endfunction

function KKRX_Chaves takes nothing returns integer
    local integer i=KKRX_pp+1
    local integer m=0
    local integer n=0
    local integer d
    local boolean tem=false
    loop
        exitwhen i>=KKRX_pn or m>1000
        set d=KKRX_Hex(SubString(KKRX_pat, i, i+1))
        exitwhen d<0 or d>9
        set m=m*10+d
        set tem=true
        set i=i+1
    endloop
    if not tem then
        return -1
    endif
    if SubString(KKRX_pat, i, i+1)=="}" then
        set KKRX_qm=m
        set KKRX_qn=m
        return i+1
    endif
    if SubString(KKRX_pat, i, i+1)!="," then
        return -1
    endif
    set i=i+1
    set tem=false
    loop
        exitwhen i>=KKRX_pn or n>1000
        set d=KKRX_Hex(SubString(KKRX_pat, i, i+1))
        exitwhen d<0 or d>9
        set n=n*10+d
        set tem=true
        set i=i+1
    endloop
    if SubString(KKRX_pat, i, i+1)!="}" then
        return -1
    endif
    if not tem then
        set n=-1
    endif
    set KKRX_qm=m
    set KKRX_qn=n
    return i+1
endfunction

function KKRX_Alt takes boolean rev returns nothing
    local integer seq=KKRX_top
    local integer base=KKRX_np
    local integer ini
    local integer pc
    local integer tipo
    local integer m
    local integer n
    local integer v
    local integer d=0
    local boolean guloso
    local boolean lit=false
    local boolean eh_lit
    local string c
    local string t
    if rev then
        set d=1
    endif
    loop
        exitwhen KKRX_pp>=KKRX_pn or KKRX_erro
        set c=SubString(KKRX_pat, KKRX_pp, KKRX_pp+1)
        exitwhen c==")"
        if c=="|" then
            set KKRX_pp=KKRX_pp+1
            set pc=KKRX_Emite(5, 0, 0, 0, "")
            call KKRX_Abre(seq, 1)
            if KKRX_np>=200 then
                set KKRX_erro=true
            endif
            exitwhen KKRX_erro
            call KKRX_Poe(seq, 4, 1, KKRX_top-seq, 0, "")
            set KKRX_pend[KKRX_np]=pc+1
            set KKRX_np=KKRX_np+1
            set seq=KKRX_top
            set lit=false
        else
            set ini=KKRX_top
            set eh_lit=false
            set t=""
            if c=="(" then
                set KKRX_pp=KKRX_pp+1
                set tipo=-1
                if SubString(KKRX_pat, KKRX_pp, KKRX_pp+1)=="?" then
                    set c=SubString(KKRX_pat, KKRX_pp+1, KKRX_pp+2)
                    if c==":" then
                        set KKRX_pp=KKRX_pp+2
                    elseif c=="=" then
                        set tipo=0
                        set KKRX_pp=KKRX_pp+2
                    elseif c=="!" then
                        set tipo=1
                        set KKRX_pp=KKRX_pp+2
                    elseif c=="<" and SubString(KKRX_pat, KKRX_pp+2, KKRX_pp+3)=="=" then
                        set tipo=2
                        set KKRX_pp=KKRX_pp+3
                    elseif c=="<" and SubString(KKRX_pat, KKRX_pp+2, KKRX_pp+3)=="!" then
                        set tipo=3
                        set KKRX_pp=KKRX_pp+3
                    elseif c=="<" then
                        set v=KKJN_PosB(KKRX_pat, ">", KKRX_pp)
                        if v<0 then
                            set KKRX_erro=true
                        else
                            set KKRX_pp=v+1
                        endif
                    else
                        set KKRX_erro=true
                    endif
                endif
                if tipo>=0 then
                    set pc=KKRX_Emite(8, tipo, 0, 0, "")
                    call KKRX_Alt(tipo>=2)
                    call KKRX_Emite(9, 0, 0, 0, "")
                    set KKRX_b[pc]=KKRX_top-pc
                else
                    call KKRX_Alt(rev)
                endif
                if SubString(KKRX_pat, KKRX_pp, KKRX_pp+1)==")" then
                    set KKRX_pp=KKRX_pp+1
                else
                    set KKRX_erro=true
                endif
            elseif c=="[" then
                call KKRX_Classe(d)
            elseif c=="." then
                set KKRX_pp=KKRX_pp+1
                call KKRX_Emite(2, 0, 0, d, "")
            elseif c=="^" then
                set KKRX_pp=KKRX_pp+1
                call KKRX_Emite(6, 0, 0, 0, "")
            elseif c=="$" then
                set KKRX_pp=KKRX_pp+1
                call KKRX_Emite(7, 0, 0, 0, "")
            elseif c=="\\" then
                set KKRX_pp=KKRX_pp+1
                set m=KKRX_nr
                set v=KKRX_Esc()
                if v==-2 then
                    if KKRX_en then
                        set t="n"
                    endif
                    call KKRX_Emite(3, m, KKRX_nr-m, d, t)
                    set t=""
                elseif v==-3 then
                    call KKRX_Emite(10, 0, 0, 0, "")
                elseif v==-4 then
                    call KKRX_Emite(10, 1, 0, 0, "")
                elseif KKRX_et=="" then
                    set KKRX_erro=true
                else
                    set t=KKRX_et
                    set eh_lit=true
                endif
            elseif c=="*" or c=="+" or c=="?" then
                set KKRX_erro=true
            else
                set t=KKRX_PCar()
                set KKRX_pp=KKRX_pp+StringLength(t)
                set eh_lit=true
            endif
            if eh_lit then
                call KKRX_Emite(1, StringLength(t), 0, d, t)
            endif
            set tipo=0
            set c=SubString(KKRX_pat, KKRX_pp, KKRX_pp+1)
            if c=="*" then
                set tipo=1
                set KKRX_pp=KKRX_pp+1
            elseif c=="+" then
                set tipo=2
                set KKRX_pp=KKRX_pp+1
            elseif c=="?" then
                set tipo=3
                set KKRX_pp=KKRX_pp+1
            elseif c=="{" then
                set v=KKRX_Chaves()
                if v>=0 then
                    set tipo=4
                    set m=KKRX_qm
                    set n=KKRX_qn
                    set KKRX_pp=v
                endif
            endif
            if tipo>0 and not KKRX_erro then
                set guloso=true
                if SubString(KKRX_pat, KKRX_pp, KKRX_pp+1)=="?" then
                    set guloso=false
                    set KKRX_pp=KKRX_pp+1
                endif
                if tipo==4 then
                    call KKRX_Repete(ini, m, n, guloso)
                else
                    call KKRX_Quant(ini, tipo, guloso)
                endif
                set eh_lit=false
            endif
            exitwhen KKRX_erro
            if rev and KKRX_top>ini then
                call KKRX_Gira(seq, ini)
                if eh_lit and lit then
                    set KKRX_s[seq]=KKRX_s[seq+1]+KKRX_s[seq]
                    set KKRX_a[seq]=KKRX_a[seq]+KKRX_a[seq+1]
                    call KKRX_Fecha(seq+1)
                endif
            elseif eh_lit and lit then
                set KKRX_s[ini-1]=KKRX_s[ini-1]+KKRX_s[ini]
                set KKRX_a[ini-1]=KKRX_a[ini-1]+KKRX_a[ini]
                set KKRX_top=KKRX_top-1
            endif
            set lit=eh_lit
        endif
    endloop
    loop
        exitwhen KKRX_np<=base
        set KKRX_np=KKRX_np-1
        set pc=KKRX_pend[KKRX_np]
        set KKRX_a[pc]=KKRX_top-pc
    endloop
endfunction

function KKRX_Alcanca takes integer fora returns boolean
    local integer n=1
    local integer pc
    local integer op
    set KKRX_carimbo=KKRX_carimbo+1
    set KKRX_wl[0]=KKRX_ini
    loop
        exitwhen n<=0
        set n=n-1
        set pc=KKRX_wl[n]
        if pc>=KKRX_ini and pc<KKRX_top and pc!=fora and KKRX_vis[pc]!=KKRX_carimbo and n<KKRX_CODIGO-2 then
            set KKRX_vis[pc]=KKRX_carimbo
            set op=KKRX_op[pc]
            if op==9 then
                return true
            elseif op==4 then
                set KKRX_wl[n]=pc+KKRX_a[pc]
                set KKRX_wl[n+1]=pc+KKRX_b[pc]
                set n=n+2
            elseif op==12 then
                set KKRX_wl[n]=pc+1
                set KKRX_wl[n+1]=pc+KKRX_b[pc]
                set n=n+2
            elseif op==5 then
                set KKRX_wl[n]=pc+KKRX_a[pc]
                set n=n+1
            elseif op==8 then
                set KKRX_wl[n]=pc+KKRX_b[pc]
                set n=n+1
            else
                set KKRX_wl[n]=pc+1
                set n=n+1
            endif
        endif
    endloop
    return false
endfunction

function KKRX_Obrig takes nothing returns nothing
    local integer pc=KKRX_ini
    set KKRX_req=""
    loop
        exitwhen pc>=KKRX_top
        if KKRX_op[pc]==1 and KKRX_d[pc]==0 and StringLength(KKRX_s[pc])>StringLength(KKRX_req) then
            if not KKRX_Alcanca(pc) then
                set KKRX_req=KKRX_s[pc]
            endif
        endif
        set pc=pc+1
    endloop
endfunction

function KKRX_CompilaEm takes string pat returns boolean
    local integer pc
    local string t=""
    set KKRX_req=""
    set KKRX_pat=pat
    set KKRX_pn=StringLength(pat)
    set KKRX_pp=0
    set KKRX_ini=KKRX_livre
    set KKRX_top=KKRX_livre
    set KKRX_nr=KKRX_livre_c
    set KKRX_np=0
    set KKRX_nl=0
    set KKRX_erro=false
    call KKRX_Alt(false)
    if KKRX_pp<KKRX_pn then
        set KKRX_erro=true
    endif
    call KKRX_Emite(9, 0, 0, 0, "")
    if KKRX_erro then
        return false
    endif
    set KKRX_pmodo=0
    set KKRX_plit=""
    set pc=KKRX_ini
    loop
        exitwhen KKRX_op[pc]!=8
        if KKRX_a[pc]==2 and KKRX_op[pc+1]==1 and t=="" then
            set t=KKRX_s[pc+1]
        endif
        set pc=pc+KKRX_b[pc]
    endloop
    if KKRX_op[pc]==1 then
        set KKRX_pmodo=1
        set KKRX_plit=KKRX_s[pc]
    elseif KKRX_op[pc]==6 then
        set KKRX_pmodo=3
    elseif t!="" then
        set KKRX_pmodo=2
        set KKRX_plit=t
    endif
    if KKRX_pmodo!=1 then
        call KKRX_Obrig()
    endif
    return true
endfunction

function KKRX_Compila takes string pat returns boolean
    local integer h=0
    local integer k=0
    local boolean ok
    if KKRX_pt!=null then
        set h=StringHash(pat)
        set k=LoadInteger(KKRX_pt, 0, h)
        if k>0 and KKRX_ppat[k]==pat then
            set KKRX_ini=KKRX_pini[k]
            set KKRX_pmodo=KKRX_pmod[k]
            set KKRX_plit=KKRX_plt[k]
            set KKRX_req=KKRX_preq[k]
            return KKRX_pok[k]
        endif
        if KKRX_livre>KKRX_CODIGO-1500 or KKRX_livre_c>1500 or KKRX_npat>=400 then
            call FlushChildHashtable(KKRX_pt, 0)
            set KKRX_npat=0
            set KKRX_livre=0
            set KKRX_livre_c=0
        endif
    else
        set KKRX_livre=0
        set KKRX_livre_c=0
    endif
    set ok=KKRX_CompilaEm(pat)
    if not ok and KKRX_livre>0 and KKRX_pt!=null then
        call FlushChildHashtable(KKRX_pt, 0)
        set KKRX_npat=0
        set KKRX_livre=0
        set KKRX_livre_c=0
        set ok=KKRX_CompilaEm(pat)
    endif
    if KKRX_pt!=null then
        set KKRX_npat=KKRX_npat+1
        set k=KKRX_npat
        set KKRX_ppat[k]=pat
        set KKRX_pok[k]=ok
        set KKRX_pini[k]=KKRX_ini
        set KKRX_pmod[k]=KKRX_pmodo
        set KKRX_plt[k]=KKRX_plit
        set KKRX_preq[k]=KKRX_req
        call SaveInteger(KKRX_pt, 0, h, k)
        if ok then
            set KKRX_livre=KKRX_top
            set KKRX_livre_c=KKRX_nr
        endif
    endif
    return ok
endfunction

function KKRX_Pal takes string ch returns boolean
    local integer v=KKRX_Cod(ch)
    return v==95 or v==256 or (v>=48 and v<=57) or (v>=65 and v<=90) or (v>=97 and v<=122)
endfunction

function KKRX_NaClasse takes integer pc,string ch returns boolean
    local integer i=KKRX_a[pc]
    local integer e=i+KKRX_b[pc]
    local integer v=-1
    loop
        exitwhen i>=e
        if KKRX_lo[i]==-2 then
            if KKRX_ls[i]==ch then
                return KKRX_s[pc]==""
            endif
        else
            if v<0 then
                set v=KKRX_Cod(ch)
            endif
            if v>=KKRX_lo[i] and v<=KKRX_hi[i] then
                return KKRX_s[pc]==""
            endif
        endif
        set i=i+1
    endloop
    return KKRX_s[pc]!=""
endfunction

function KKRX_Antes takes integer sp returns integer
    local integer j=sp-1
    loop
        exitwhen j<=0
        exitwhen not KKJN_IsCont(SubString(KKRX_str, j, j+1))
        set j=j-1
    endloop
    return j
endfunction

function KKRX_Depois takes integer sp returns integer
    local integer j=sp+1
    loop
        exitwhen j>=KKRX_n
        exitwhen not KKJN_IsCont(SubString(KKRX_str, j, j+1))
        set j=j+1
    endloop
    return j
endfunction

function KKRX_Roda takes integer pc,integer sp returns integer
    local integer base=KKRX_sp
    local integer op
    local integer k
    local integer j
    local boolean ok
    local boolean w1
    local string ch
    loop
        set KKRX_passos=KKRX_passos+1
        if KKRX_passos>KKRX_TETO then
            set KKRX_estouro=true
        endif
        if KKRX_estouro then
            set KKRX_sp=base
            return -1
        endif
        set op=KKRX_op[pc]
        set ok=true
        if op==1 then
            set k=KKRX_a[pc]
            if KKRX_d[pc]==0 then
                if sp+k<=KKRX_n and SubString(KKRX_str, sp, sp+k)==KKRX_s[pc] then
                    set sp=sp+k
                else
                    set ok=false
                endif
            elseif sp-k>=0 and SubString(KKRX_str, sp-k, sp)==KKRX_s[pc] then
                set sp=sp-k
            else
                set ok=false
            endif
            set pc=pc+1
        elseif op==4 then
            if KKRX_sp>=KKRX_PILHA then
                set KKRX_estouro=true
                set KKRX_sp=base
                return -1
            endif
            set KKRX_spc[KKRX_sp]=pc+KKRX_b[pc]
            set KKRX_ssp[KKRX_sp]=sp
            set KKRX_sp=KKRX_sp+1
            set pc=pc+KKRX_a[pc]
        elseif op==2 or op==3 then
            if KKRX_d[pc]==0 then
                if sp>=KKRX_n then
                    set ok=false
                else
                    set k=KKRX_Depois(sp)
                    set ch=SubString(KKRX_str, sp, k)
                endif
            elseif sp<=0 then
                set ok=false
            else
                set k=KKRX_Antes(sp)
                set ch=SubString(KKRX_str, k, sp)
            endif
            if ok then
                if op==2 then
                    set ok=ch!="\n"
                else
                    set ok=KKRX_NaClasse(pc, ch)
                endif
                set sp=k
                set pc=pc+1
            endif
        elseif op==5 then
            set pc=pc+KKRX_a[pc]
        elseif op==6 then
            set ok=sp==0
            set pc=pc+1
        elseif op==7 then
            set ok=sp==KKRX_n or (sp==KKRX_n-1 and SubString(KKRX_str, sp, KKRX_n)=="\n")
            set pc=pc+1
        elseif op==8 then
            set k=KKRX_a[pc]
            set j=KKRX_Roda(pc+1, sp)
            if KKRX_estouro then
                set KKRX_sp=base
                return -1
            endif
            set ok=(j>=0)==(k==0 or k==2)
            set pc=pc+KKRX_b[pc]
        elseif op==9 then
            set KKRX_sp=base
            return sp
        elseif op==10 then
            set w1=false
            if sp>0 then
                set w1=KKRX_Pal(SubString(KKRX_str, KKRX_Antes(sp), sp))
            endif
            set ok=false
            if sp<KKRX_n then
                set ok=KKRX_Pal(SubString(KKRX_str, sp, KKRX_Depois(sp)))
            endif
            set ok=(w1!=ok)==(KKRX_a[pc]==0)
            set pc=pc+1
        elseif op==11 then
            if KKRX_sp>=KKRX_PILHA then
                set KKRX_estouro=true
                set KKRX_sp=base
                return -1
            endif
            set k=KKRX_a[pc]
            set KKRX_spc[KKRX_sp]=0-(k+1)
            set KKRX_ssp[KKRX_sp]=KKRX_reg[k]
            set KKRX_sp=KKRX_sp+1
            set KKRX_reg[k]=sp
            set pc=pc+1
        elseif op==12 then
            if sp==KKRX_reg[KKRX_a[pc]] then
                set pc=pc+KKRX_b[pc]
            else
                set pc=pc+1
            endif
        else
            set ok=false
        endif
        if not ok then
            loop
                if KKRX_sp<=base then
                    return -1
                endif
                set KKRX_sp=KKRX_sp-1
                set pc=KKRX_spc[KKRX_sp]
                exitwhen pc>=0
                set KKRX_reg[0-pc-1]=KKRX_ssp[KKRX_sp]
            endloop
            set sp=KKRX_ssp[KKRX_sp]
        endif
    endloop
    return -1
endfunction

function KKRX_Busca takes integer de returns integer
    local integer p=de
    local integer q
    local integer e
    local integer L=StringLength(KKRX_plit)
    loop
        exitwhen p>KKRX_n or KKRX_estouro
        if KKRX_pmodo==1 then
            set q=KKJN_PosB(KKRX_str, KKRX_plit, p)
            if q<0 then
                return -1
            endif
            set p=q
        elseif KKRX_pmodo==2 then
            set q=p-L
            if q<0 then
                set q=0
            endif
            set q=KKJN_PosB(KKRX_str, KKRX_plit, q)
            if q<0 then
                return -1
            endif
            set p=q+L
        elseif KKRX_pmodo==3 and p>0 then
            return -1
        endif
        set e=KKRX_Roda(KKRX_ini, p)
        if e>=0 then
            set KKRX_fim=e
            return p
        endif
        if KKRX_pmodo==1 or KKRX_pmodo==2 then
            set p=p+1
        elseif p>=KKRX_n then
            return -1
        else
            set p=KKRX_Depois(p)
        endif
    endloop
    return -1
endfunction

function KKRX_Enesimo takes integer de,integer idx returns string
    local integer p
    local integer k=0
    loop
        set p=KKRX_Busca(de)
        if p<0 then
            set KKRX_prox=-1
            return ""
        endif
        if KKRX_fim>p then
            set de=KKRX_fim
        elseif KKRX_fim>=KKRX_n then
            set de=KKRX_n+1
        else
            set de=KKRX_Depois(KKRX_fim)
        endif
        exitwhen k>=idx
        set k=k+1
    endloop
    set KKRX_prox=de
    return SubString(KKRX_str, p, KKRX_fim)
endfunction

function KKRX_Vaga takes string str,string pat,integer idx returns integer
    local integer h=StringHash(str)/2+StringHash(pat)/4+idx*131
    set h=h-(h/1024)*1024
    if h<0 then
        set h=h+1024
    endif
    return h
endfunction

function KKRX_Meta takes string k,boolean kv returns boolean
    local integer i=0
    local integer n=StringLength(k)
    local string c
    loop
        exitwhen i>=n
        set c=SubString(k, i, i+1)
        if c=="\\" or c=="[" or c=="]" or c=="(" or c==")" or c=="{" or c=="}" or c=="." or c=="*" or c=="+" or c=="?" or c=="^" or c=="$" or c=="|" then
            return true
        endif
        if kv and (c=="," or c==":" or c=="\n") then
            return true
        endif
        set i=i+1
    endloop
    return false
endfunction

function KKRX_Dic takes string str returns integer
    local integer slot=StringHash(str)
    local integer i=0
    local integer n=StringLength(str)
    local integer e
    local integer c
    local integer h
    local string k
    set slot=slot-(slot/512)*512
    if slot<0 then
        set slot=slot+512
    endif
    if KKRX_dv[slot] and KKRX_dt[slot]==str then
        return slot
    endif
    call FlushChildHashtable(KKRX_dic, slot)
    call FlushChildHashtable(KKRX_dic, slot+512)
    loop
        exitwhen i>n
        set e=KKJN_PosB(str, ",", i)
        if e<0 then
            set e=n
        endif
        set c=KKJN_PosB(str, ":", i)
        if c>=0 and c<e then
            set k=SubString(str, i, c)
            set h=StringHash(k)
            if not HaveSavedString(KKRX_dic, slot, h) then
                call SaveStr(KKRX_dic, slot, h, k)
                call SaveStr(KKRX_dic, slot+512, h, SubString(str, c+1, e))
            elseif LoadStr(KKRX_dic, slot, h)!=k then
                call SaveBoolean(KKRX_dic, slot, h, true)
            endif
        endif
        set i=e+1
    endloop
    set KKRX_dt[slot]=str
    set KKRX_dv[slot]=true
    return slot
endfunction

function KKRX_Chave takes string str,string pat returns string
    local integer n=StringLength(pat)
    local integer tipo=0
    local integer slot
    local integer h
    local string c
    local string k
    local string v
    set KKRX_rv=-1
    if n<24 then
        return ""
    endif
    set c=SubString(pat, 0, 9)
    if c!="(?<=(,|^)" and c!="(?<=(^|,)" then
        return ""
    endif
    set c=SubString(pat, n-14, n)
    if c==":)(.*?)(?=,|$)" or c==":)(.*?)(?=$|,)" then
        set tipo=1
        set k=SubString(pat, 9, n-14)
    else
        set c=SubString(pat, n-17, n)
        if c==":)([^:,]*)(?=$|,)" or c==":)([^:,]*)(?=,|$)" then
            set tipo=2
            set k=SubString(pat, 9, n-17)
        else
            return ""
        endif
    endif
    if k=="" or KKRX_Meta(k, true) then
        return ""
    endif
    if StringLength(str)>0 and SubString(str, StringLength(str)-1, StringLength(str))=="\n" then
        return ""
    endif
    set slot=KKRX_Dic(str)
    set h=StringHash(k)
    if not HaveSavedString(KKRX_dic, slot, h) then
        set KKRX_rv=1
        return ""
    endif
    if LoadStr(KKRX_dic, slot, h)!=k or LoadBoolean(KKRX_dic, slot, h) then
        return ""
    endif
    set v=LoadStr(KKRX_dic, slot+512, h)
    if KKJN_PosB(v, "\n", 0)>=0 or (tipo==2 and KKJN_PosB(v, ":", 0)>=0) then
        return ""
    endif
    set KKRX_rv=1
    return v
endfunction

function KKRX_Regex takes string str,string pat,integer idx returns string
    local integer v
    local integer w
    local integer de=0
    local integer k=0
    local string r
    if str==null or pat==null or idx<0 then
        return ""
    endif
    if idx==0 and KKRX_dic!=null then
        set r=KKRX_Chave(str, pat)
        if KKRX_rv>0 then
            return r
        endif
    endif
    set v=KKRX_Vaga(str, pat, idx)
    if KKRX_mv[v] and KKRX_mi[v]==idx and KKRX_mt[v]==str and KKRX_mp[v]==pat then
        return KKRX_mr[v]
    endif
    if idx>0 then
        set w=KKRX_Vaga(str, pat, idx-1)
        if KKRX_mv[w] and KKRX_mi[w]==idx-1 and KKRX_mt[w]==str and KKRX_mp[w]==pat then
            if KKRX_me[w]<0 then
                return ""
            endif
            set de=KKRX_me[w]
            set k=idx
        endif
    endif
    if not KKRX_Compila(pat) then
        return ""
    endif
    if KKRX_req!="" and KKJN_PosB(str, KKRX_req, de)<0 then
        set KKRX_prox=-1
        set r=""
    else
        set KKRX_str=str
        set KKRX_n=StringLength(str)
        set KKRX_passos=0
        set KKRX_estouro=false
        set KKRX_sp=0
        set r=KKRX_Enesimo(de, idx-k)
        if KKRX_estouro then
            return ""
        endif
    endif
    set KKRX_mv[v]=true
    set KKRX_mt[v]=str
    set KKRX_mp[v]=pat
    set KKRX_mi[v]=idx
    set KKRX_mr[v]=r
    set KKRX_me[v]=KKRX_prox
    return r
endfunction

function KKRX_Conta takes string str,string pat returns boolean
    local integer v=KKRX_Vaga(str, pat, -7)
    local integer de=0
    local integer c=0
    if KKRX_mv[v] and KKRX_mi[v]==-7 and KKRX_mt[v]==str and KKRX_mp[v]==pat then
        set KKRX_rc=S2I(KKRX_mr[v])
        return true
    endif
    if not KKRX_Compila(pat) then
        return false
    endif
    set KKRX_str=str
    set KKRX_n=StringLength(str)
    set KKRX_passos=0
    set KKRX_estouro=false
    set KKRX_sp=0
    if KKRX_req!="" and KKJN_PosB(str, KKRX_req, 0)<0 then
        set de=KKRX_n+1
    endif
    loop
        exitwhen de>KKRX_n
        call KKRX_Enesimo(de, 0)
        exitwhen KKRX_prox<0
        set c=c+1
        set de=KKRX_prox
    endloop
    if KKRX_estouro then
        return false
    endif
    set KKRX_mv[v]=true
    set KKRX_mt[v]=str
    set KKRX_mp[v]=pat
    set KKRX_mi[v]=-7
    set KKRX_mr[v]=I2S(c)
    set KKRX_me[v]=0
    set KKRX_rc=c
    return true
endfunction

//{{KK_FIMSE:KK_JN_REGEX}}
function JNStringContains takes string str,string sub returns boolean
    if str==null or sub==null then
        return false
    endif
    //{{KK_SE:KK_JN_REGEX}}
    if KKJN_MAcha(2, str, sub, "") then
        return KKJN_mn[KKJN_mv]==1
    endif
    if KKJN_PosB(str, sub, 0)>=0 then
        call KKJN_MPoe(2, str, sub, "", "", 1)
        return true
    endif
    call KKJN_MPoe(2, str, sub, "", "", 0)
    return false
    //{{KK_FIMSE:KK_JN_REGEX}}
    return KKJN_PosB(str, sub, 0)>=0
endfunction

function JNStringCount takes string str,string sub returns integer
    local integer m
    local integer i=0
    local integer c=0
    local integer p
    if str==null or sub==null then
        return 0
    endif
    //{{KK_SE:KK_JN_REGEX}}
    if KKRX_Meta(sub, false) and KKRX_Conta(str, sub) then
        return KKRX_rc
    endif
    if KKJN_MAcha(4, str, sub, "") then
        return KKJN_mn[KKJN_mv]
    endif
    //{{KK_FIMSE:KK_JN_REGEX}}
    set m=StringLength(sub)
    if m<=0 then
        return StringLength(str)+1
    endif
    loop
        set p=KKJN_PosB(str, sub, i)
        exitwhen p<0
        set c=c+1
        set i=p+m
    endloop
    //{{KK_SE:KK_JN_REGEX}}
    call KKJN_MPoe(4, str, sub, "", "", c)
    //{{KK_FIMSE:KK_JN_REGEX}}
    return c
endfunction

function JNStringReverse takes string str returns string
    local integer i
    local string r=""
    if str==null then
        return ""
    endif
    set i=KKJN_CharLen(str)-1
    loop
        exitwhen i<0
        set r=r+JNStringSub(str, i, 1)
        set i=i-1
    endloop
    return r
endfunction

function JNStringTrimStart takes string str returns string
    local integer n
    local integer i=0
    local string b
    if str==null then
        return ""
    endif
    set n=StringLength(str)
    loop
        exitwhen i>=n
        set b=SubString(str, i, i+1)
        if b==" " or b=="\t" or b=="\r" or b=="\n" then
            set i=i+1
        elseif SubString(str, i, i+2)==KKJN_NBSP then
            set i=i+2
        elseif SubString(str, i, i+3)==KKJN_ESP_CJK then
            set i=i+3
        else
            exitwhen true
        endif
    endloop
    return SubString(str, i, n)
endfunction

function JNStringTrimEnd takes string str returns string
    local integer i
    local string b
    if str==null then
        return ""
    endif
    set i=StringLength(str)
    loop
        exitwhen i<=0
        set b=SubString(str, i-1, i)
        if b==" " or b=="\t" or b=="\r" or b=="\n" then
            set i=i-1
        elseif i>=2 and SubString(str, i-2, i)==KKJN_NBSP then
            set i=i-2
        elseif i>=3 and SubString(str, i-3, i)==KKJN_ESP_CJK then
            set i=i-3
        else
            exitwhen true
        endif
    endloop
    return SubString(str, 0, i)
endfunction

function JNStringTrim takes string str returns string
    return JNStringTrimEnd(JNStringTrimStart(str))
endfunction

function JNStringInsert takes string str,integer index,string val returns string
    local integer n
    local integer b
    if str==null then
        set str=""
    endif
    if val==null then
        set val=""
    endif
    set n=KKJN_CharLen(str)
    if index<0 then
        set index=0
    endif
    loop
        exitwhen n>=index
        set str=str+" "
        set n=n+1
    endloop
    set b=KKJN_CharToByte(str, index)
    return SubString(str, 0, b)+val+SubString(str, b, StringLength(str))
endfunction

function JNStringReplace takes string str,string old,string newstr returns string
    local integer n
    local integer m
    local integer i=0
    local integer p
    local string r=""
    if str==null or old==null or old=="" then
        return str
    endif
    if newstr==null then
        set newstr=""
    endif
    //{{KK_SE:KK_JN_REGEX}}
    if KKJN_MAcha(1, str, old, newstr) then
        return KKJN_mr[KKJN_mv]
    endif
    //{{KK_FIMSE:KK_JN_REGEX}}
    set n=StringLength(str)
    set m=StringLength(old)
    loop
        set p=KKJN_PosB(str, old, i)
        exitwhen p<0
        set r=r+SubString(str, i, p)+newstr
        set i=p+m
    endloop
    //{{KK_SE:KK_JN_REGEX}}
    return KKJN_MPoe(1, str, old, newstr, r+SubString(str, i, n), 0)
    //{{KK_FIMSE:KK_JN_REGEX}}
    return r+SubString(str, i, n)
endfunction

function JNStringRegex takes string str,string regex,integer index returns string
    if index==0 and regex==KKJN_B64RX then
        if str==null then
            return ""
        endif
        if KKJN_B64Le(KKJN_b64fr, str)!=null then
            return str
        endif
        if not KKJN_B64Valida(str) then
            return ""
        endif
        return str
    endif
    //{{KK_SE:KK_JN_REGEX}}
    return KKRX_Regex(str, regex, index)
    //{{KK_FIMSE:KK_JN_REGEX}}
    return ""
endfunction

function KKJN_EhHex takes string c returns boolean
    local integer i=0
    if StringLength(c)!=1 then
        return false
    endif
    loop
        exitwhen i>=22
        if SubString("0123456789abcdefABCDEF", i, i+1)==c then
            return true
        endif
        set i=i+1
    endloop
    return false
endfunction

function JNStringCalcLines takes string str,integer length returns integer
    local integer n
    local integer i=0
    local integer j
    local integer k
    local integer linhas=1
    local integer linha=0
    local integer pal=0
    local string c
    local string d
    local boolean mede
    if str==null or length<=0 then
        return 0
    endif
    set str=JNStringTrimEnd(str)
    set n=StringLength(str)
    loop
        exitwhen i>=n
        set c=SubString(str, i, i+1)
        set j=i+1
        loop
            exitwhen j>=n or not KKJN_IsCont(SubString(str, j, j+1))
            set j=j+1
        endloop
        if c==" " then
            set pal=pal+1
            set linha=linha+pal
            set pal=0
            set i=j
        elseif j-i==1 and (c=="\n" or c=="\r" or c=="|") then
            set d=SubString(str, j, j+1)
            set mede=false
            if c=="\n" then
                set linha=0
                set pal=0
                set linhas=linhas+1
                if j>=n or d==" " then
                    set pal=pal+1
                endif
            elseif c=="\r" then
                set mede=false
            elseif d=="c" or d=="C" then
                set k=0
                loop
                    exitwhen k>=8 or not KKJN_EhHex(SubString(str, j+1+k, j+2+k))
                    set k=k+1
                endloop
                if k>=8 then
                    set j=j+9
                else
                    set pal=pal+1
                    set mede=true
                endif
            elseif d=="r" or d=="R" then
                set j=j+1
            elseif d=="n" or d=="N" then
                set j=j+1
                set linha=0
                set pal=0
                set linhas=linhas+1
                if j>=n or SubString(str, j, j+1)==" " then
                    set pal=pal+1
                endif
            else
                set pal=pal+1
                set mede=true
            endif
            if mede then
                if pal>=length then
                    set pal=0
                    set linhas=linhas+1
                elseif linha>0 and pal+linha+1>=length then
                    set linha=0
                    set linhas=linhas+1
                endif
            endif
            set i=j
        else
            if j-i==1 or (j-i==2 and HaveSavedBoolean(KKJN_cont, 2, StringHash(SubString(str, i, j)))) then
                set pal=pal+1
            else
                set pal=pal+2
            endif
            if pal>=length then
                set pal=0
                set linhas=linhas+1
            elseif linha>0 and pal+linha+1>=length then
                set linha=0
                set linhas=linhas+1
            endif
            set i=j
        endif
    endloop
    return linhas
endfunction

function KKJN_B64Char takes integer v returns string
    return SubString(KKJN_B64, v, v+1)
endfunction

function KKJN_B64Val takes string ch returns integer
    local integer k=DB_ord(ch)
    if k<0 then
        return -1
    endif
    return KKJN_b64i[k]-1
endfunction

function KKJN_B64Le takes hashtable ht,string de returns string
    local integer h
    if ht==null or de==null then
        return null
    endif
    set h=StringHash(de)
    if HaveSavedString(ht, 0, h) and LoadStr(ht, 0, h)==de then
        return LoadStr(ht, 1, h)
    endif
    return null
endfunction

function KKJN_B64Poe takes hashtable ht,string de,string para returns nothing
    local integer h
    if ht==null or de==null or para==null or KKJN_b64n>=8192 then
        return
    endif
    set h=StringHash(de)
    if not HaveSavedString(ht, 0, h) or LoadStr(ht, 0, h)!=de then
        set KKJN_b64n=KKJN_b64n+1
    endif
    call SaveStr(ht, 0, h, de)
    call SaveStr(ht, 1, h, para)
endfunction

function KKJN_B64Valida takes string s returns boolean
    local integer n=StringLength(s)
    local integer i=0
    if n==0 then
        return true
    endif
    if n-(n/4)*4!=0 then
        return false
    endif
    if SubString(s, n-1, n)=="=" then
        if SubString(s, n-2, n-1)=="=" then
            if n<4 then
                return false
            endif
            set n=n-2
        else
            set n=n-1
        endif
    endif
    loop
        exitwhen i>=n
        if KKJN_B64Val(SubString(s, i, i+1))<0 then
            return false
        endif
        set i=i+1
    endloop
    return true
endfunction

function KKJN_B64Enc takes string str returns string
    local integer n
    local integer i=0
    local integer a
    local integer b
    local integer c
    local string r=""
    if str==null or str=="" then
        return ""
    endif
    set n=StringLength(str)
    loop
        exitwhen i>=n
        set a=DB_ord(SubString(str, i, i+1))
        set b=-1
        set c=-1
        if i+1<n then
            set b=DB_ord(SubString(str, i+1, i+2))
            if b<0 then
                return str
            endif
        endif
        if i+2<n then
            set c=DB_ord(SubString(str, i+2, i+3))
            if c<0 then
                return str
            endif
        endif
        if a<0 then
            return str
        endif
        set r=r+KKJN_B64Char(a/4)
        if b<0 then
            set r=r+KKJN_B64Char(ModuloInteger(a, 4)*16)+"=="
        elseif c<0 then
            set r=r+KKJN_B64Char(ModuloInteger(a, 4)*16+b/16)+KKJN_B64Char(ModuloInteger(b, 16)*4)+"="
        else
            set r=r+KKJN_B64Char(ModuloInteger(a, 4)*16+b/16)+KKJN_B64Char(ModuloInteger(b, 16)*4+c/64)+KKJN_B64Char(ModuloInteger(c, 64))
        endif
        set i=i+3
    endloop
    return r
endfunction

function JNStringToBase64 takes string str returns string
    local string r
    if str==null or str=="" then
        return ""
    endif
    set r=KKJN_B64Le(KKJN_b64to, str)
    if r!=null then
        return r
    endif
    set r=KKJN_B64Enc(str)
    call KKJN_B64Poe(KKJN_b64to, str, r)
    if r!=str then
        call KKJN_B64Poe(KKJN_b64fr, r, str)
    endif
    return r
endfunction

function KKJN_B64Dec takes string str returns string
    local integer n
    local integer i=0
    local integer a
    local integer b
    local integer c
    local integer d
    local integer v
    local string r=""
    if str==null or str=="" then
        return ""
    endif
    set n=StringLength(str)
    if ModuloInteger(n, 4)!=0 then
        return str
    endif
    loop
        exitwhen i>=n
        set a=KKJN_B64Val(SubString(str, i, i+1))
        set b=KKJN_B64Val(SubString(str, i+1, i+2))
        set c=-2
        set d=-2
        if SubString(str, i+2, i+3)!="=" then
            set c=KKJN_B64Val(SubString(str, i+2, i+3))
        endif
        if SubString(str, i+3, i+4)!="=" then
            set d=KKJN_B64Val(SubString(str, i+3, i+4))
        endif
        if a<0 or b<0 or c==-1 or d==-1 or (c==-2 and d!=-2) or ((c==-2 or d==-2) and i+4<n) then
            return str
        endif
        set v=a*4+b/16
        if v<32 or v>126 then
            return str
        endif
        set r=r+DB_CHR[v]
        if c>=0 then
            set v=ModuloInteger(b, 16)*16+c/4
            if v<32 or v>126 then
                return str
            endif
            set r=r+DB_CHR[v]
            if d>=0 then
                set v=ModuloInteger(c, 4)*64+d
                if v<32 or v>126 then
                    return str
                endif
                set r=r+DB_CHR[v]
            endif
        endif
        set i=i+4
    endloop
    return r
endfunction

function JNStringFromBase64 takes string str returns string
    local string r
    if str==null or str=="" then
        return ""
    endif
    set r=KKJN_B64Le(KKJN_b64fr, str)
    if r!=null then
        return r
    endif
    set r=KKJN_B64Dec(str)
    if r!=str then
        call KKJN_B64Poe(KKJN_b64fr, str, r)
        call KKJN_B64Poe(KKJN_b64to, r, str)
    endif
    return r
endfunction

function JNUse takes nothing returns boolean
    return {{KK_JN_USE}}
endfunction

function JNGetConnectionState takes nothing returns integer
    return {{KK_JN_CONEXAO}}
endfunction

function IsHostPlayer takes nothing returns boolean
    return {{KK_JN_HOST}}
endfunction

function JNOpenBrowser takes string Address returns nothing
    if Address!=null and Address!="" then
        call DisplayTimedTextToPlayer(GetLocalPlayer(), 0.0, 0.0, 30.0, Address)
    endif
endfunction

function JNI2R takes integer i returns real
    local boolean neg=i<0
    local integer e
    local integer m
    local real v
    if i==0 or i==-2147483647-1 then
        return 0.0
    endif
    if neg then
        set i=i+2147483647+1
    endif
    set e=i/8388608
    set m=i-e*8388608
    if e==0 then
        set v=I2R(m)
        set e=-149
    else
        set v=1.0+I2R(m)/8388608.0
        set e=e-127
    endif
    loop
        exitwhen e<=0
        set v=v*2.0
        set e=e-1
    endloop
    loop
        exitwhen e>=0
        set v=v*0.5
        set e=e+1
    endloop
    if neg then
        return -v
    endif
    return v
endfunction

function JNR2I takes real r returns integer
    local integer e=127
    local integer m
    local real a=r
    if not (r!=0.0) then
        return 0
    endif
    if r<0.0 then
        set a=-r
    endif
    loop
        exitwhen a<2.0 or e>=254
        set a=a*0.5
        set e=e+1
    endloop
    loop
        exitwhen a>=1.0 or e<=1
        set a=a*2.0
        set e=e-1
    endloop
    if a<1.0 then
        set m=R2I(a*8388608.0)
        set e=0
    else
        set m=R2I((a-1.0)*8388608.0)
    endif
    if r<0.0 then
        return e*8388608+m-2147483647-1
    endif
    return e*8388608+m
endfunction

function JNGetModuleHandle takes string moduleName returns integer
    //{{KK_SE:KK_JN_MIX}}
    if StringLength(moduleName)>4 and StringCase(SubString(moduleName, StringLength(moduleName)-4, StringLength(moduleName)), false)==".mix" then
        return 1
    endif
    //{{KK_FIMSE:KK_JN_MIX}}
    return 0
endfunction

function JNFindModuleHandle takes integer offset,integer signature returns integer
    return 0
endfunction

function JNMemoryGetByte takes integer offset returns integer
    return 0
endfunction

function JNMemorySetByte takes integer offset,integer value returns nothing
endfunction

//{{KK_SE:KK_JN_CARTAO}}
function KKJN_disponivel takes player p,integer id,boolean disponivel returns nothing
    call SetPlayerAbilityAvailable(p, id, disponivel)
    if p!=null then
        if disponivel then
            call RemoveSavedBoolean(KKJN_cb_fora, GetPlayerId(p), id)
        else
            call SaveBoolean(KKJN_cb_fora, GetPlayerId(p), id, true)
        endif
        set KKJN_cb_t=-1.0
    endif
endfunction

function KKJN_disponivel_bj takes boolean disponivel,integer id,player p returns nothing
    call KKJN_disponivel(p, id, disponivel)
endfunction

function KKJN_cb_tecla takes integer id returns boolean
    local integer v=LoadInteger(KKJN_cb_fora, -1, id)
    if v==0 then
        set v=2
        if EXExecuteScript("(require'jass.slk').ability["+I2S(id)+"].Hotkey")!="" then
            set v=1
        endif
        call SaveInteger(KKJN_cb_fora, -1, id, v)
    endif
    return v==1
endfunction

function KKJN_cb_calcula takes nothing returns nothing
    local unit u=DzGetSelectedLeaderUnit()
    local integer i=0
    local integer k=0
    local integer id
    local integer x
    local integer y
    local integer dono=0
    local integer n=0
    local integer array sobra
    local integer passo
    local real agora=0.0
    local ability a
    if KKJN_cb_relogio!=null then
        set agora=TimerGetElapsed(KKJN_cb_relogio)
    endif
    if u==KKJN_cb_u and agora>=KKJN_cb_t and agora-KKJN_cb_t<0.02 then
        set u=null
        return
    endif
    set KKJN_cb_u=u
    set KKJN_cb_t=agora
    loop
        exitwhen i>=12
        set KKJN_cb_hab[i]=0
        set i=i+1
    endloop
    if u!=null then
        set dono=GetPlayerId(GetOwningPlayer(u))
        loop
            set a=BlzGetUnitAbilityByIndex(u, k)
            exitwhen a==null or k>=200
            set id=BlzGetAbilityId(a)
            if id!='Amov' and id!='Aatk' and GetUnitAbilityLevel(u, id)>0 and not LoadBoolean(KKJN_cb_fora, dono, id) then
                set x=BlzGetAbilityPosX(id)
                set y=BlzGetAbilityPosY(id)
                if x>=0 and x<4 and y>=0 and y<3 and KKJN_cb_hab[y*4+x]==0 then
                    set KKJN_cb_hab[y*4+x]=id
                elseif n<24 then
                    set sobra[n]=id
                    set n=n+1
                endif
            endif
            set k=k+1
        endloop
        set passo=0
        loop
            exitwhen passo>1
            set k=0
            loop
                exitwhen k>=n
                if sobra[k]!=0 and (passo==1 or KKJN_cb_tecla(sobra[k])) then
                    set i=1
                    loop
                        exitwhen i>=11 or KKJN_cb_hab[i]==0
                        set i=i+1
                    endloop
                    if i<11 then
                        set KKJN_cb_hab[i]=sobra[k]
                    endif
                    set sobra[k]=0
                endif
                set k=k+1
            endloop
            set passo=passo+1
        endloop
    endif
    set a=null
    set u=null
endfunction

//{{KK_FIMSE:KK_JN_CARTAO}}
//{{KK_SE:KK_JN_QUADRO}}
function KKJN_quadro_b0 takes integer id returns integer
    local framehandle f=DB_fh(id)
    if f==null then
        return 0
    endif
    if DB_simples_tipo(id)!=0 then
        set f=null
        if LoadBoolean(DB_frame_ht,id,2) then
            return 1
        endif
        return 0
    endif
    if BlzFrameIsVisible(f) then
        set f=null
        return 0
    endif
    set f=null
    return 1
endfunction
//{{KK_FIMSE:KK_JN_QUADRO}}
//{{KK_SE:KK_JN_INFO}}
function KKJN_info_esconde takes nothing returns nothing
    local integer i=0
    set KKJN_info_tent=KKJN_info_tent+1
    if KKJN_info_f[0]==null then
        set KKJN_info_f[0]=BlzGetFrameByName("SimpleInfoPanelUnitDetail", 0)
    endif
    if KKJN_info_f[1]==null then
        set KKJN_info_f[1]=BlzGetFrameByName("SimpleInfoPanelBuildingDetail", 0)
    endif
    if KKJN_info_f[2]==null then
        set KKJN_info_f[2]=BlzGetFrameByName("SimpleInfoPanelItemDetail", 0)
    endif
    if KKJN_info_f[3]==null then
        set KKJN_info_f[3]=BlzGetFrameByName("SimpleInfoPanelDestructableDetail", 0)
    endif
    if KKJN_info_f[4]==null then
        set KKJN_info_f[4]=BlzGetFrameByName("SimpleInfoPanelCargoDetail", 0)
    endif
    if KKJN_info_f[5]==null then
        set KKJN_info_f[5]=BlzGetFrameByName("SimpleHeroLevelBar", 0)
    endif
    if KKJN_info_f[6]==null then
        set KKJN_info_f[6]=BlzGetFrameByName("SimpleInventoryBar", 0)
    endif
    if KKJN_info_f[7]==null then
        set KKJN_info_f[7]=BlzGetFrameByName("SimpleInventoryCover", 0)
    endif
    if KKJN_info_f[8]==null then
        set KKJN_info_f[8]=BlzGetFrameByName("SimpleInfoPanel", 0)
    endif
    if KKJN_info_f[9]==null then
        set KKJN_info_f[9]=BlzGetFrameByName("SimpleInfoPanelIconHero", 0)
    endif
    if KKJN_info_f[10]==null then
        set KKJN_info_f[10]=BlzGetFrameByName("SimpleInfoPanelIconRank", 0)
    endif
    if KKJN_info_f[11]==null then
        set KKJN_info_f[11]=BlzGetFrameByName("SimpleInfoPanelIconArmor", 0)
    endif
    if KKJN_info_f[12]==null then
        set KKJN_info_f[12]=BlzGetFrameByName("SimpleInfoPanelIconDamage", 0)
    endif
    if KKJN_info_f[13]==null then
        set KKJN_info_f[13]=BlzGetFrameByName("SimpleInfoPanelIconAlly", 0)
    endif
    if KKJN_info_f[14]==null then
        set KKJN_info_f[14]=BlzGetFrameByName("SimpleInfoPanelIconGold", 0)
    endif
    if KKJN_info_f[15]==null then
        set KKJN_info_f[15]=BlzGetFrameByName("SimpleInfoPanelIconFood", 0)
    endif
    if KKJN_info_f[16]==null then
        set KKJN_info_f[16]=BlzGetOriginFrame(ORIGIN_FRAME_PORTRAIT, 0)
    endif
    loop
        exitwhen i>=KKJN_info_n
        if KKJN_info_f[i]!=null and BlzFrameIsVisible(KKJN_info_f[i]) then
            call BlzFrameSetVisible(KKJN_info_f[i], false)
        endif
        set i=i+1
    endloop
endfunction

function KKJN_info_1_28 takes nothing returns nothing
    if not KKJN_info_on then
        set KKJN_info_on=true
        call TimerStart(KKJN_info_t, 0.03, true, function KKJN_info_esconde)
    endif
endfunction
//{{KK_FIMSE:KK_JN_INFO}}
function JNMemoryGetInteger takes integer offset returns integer
    local integer i
    if offset==0xD05000 then
        set i=BlzGetLocalClientWidth()
        if i<=0 then
            return 1
        endif
        return i
    elseif offset==0xD05004 then
        set i=BlzGetLocalClientHeight()
        if i<=0 then
            return 1
        endif
        return i
    elseif offset==0xD05158 then
        return BlzGetMouseScreenPosX()
    elseif offset==0xD0515C then
        return BlzGetMouseScreenPosY()
    endif
    //{{KK_SE:KK_JN_CARTAO}}
    if KKJN_cb!=null then
        set i=LoadInteger(KKJN_cb, 0, offset)
        if i>0 then
            call KKJN_cb_calcula()
            if KKJN_cb_hab[ModuloInteger(i-1, 16)]==0 then
                return 0
            elseif i>16 then
                return 1
            endif
            return KKJN_CB_DADO+(i-1)*16
        endif
        if offset>=KKJN_CB_DADO and offset<KKJN_CB_DADO+192 then
            set i=offset-KKJN_CB_DADO
            if ModuloInteger(i, 16)==4 then
                call KKJN_cb_calcula()
                return KKJN_cb_hab[i/16]
            endif
        endif
    endif
    //{{KK_FIMSE:KK_JN_CARTAO}}
    //{{KK_SE:KK_UI_CAIXA}}
    if DB_caixa_e(offset) then
        return DB_caixa_le(offset)
    endif
    //{{KK_FIMSE:KK_UI_CAIXA}}
    return 0
endfunction

function JNMemorySetInteger takes integer offset,integer value returns nothing
    //{{KK_SE:KK_UI_CAIXA}}
    if DB_caixa_e(offset) then
        call DB_caixa_poe(offset, value)
    endif
    //{{KK_FIMSE:KK_UI_CAIXA}}
endfunction

function JNMemoryGetReal takes integer offset returns real
    return 0.0
endfunction

function JNMemorySetReal takes integer offset,real value returns nothing
endfunction

function JNMemoryGetString takes integer offset,integer length returns string
    return ""
endfunction

function JNMemorySetString takes integer offset,string value returns nothing
endfunction

function JNProcCall takes integer callConv,integer address,hashtable params returns boolean
    return false
endfunction

function JNGetMaxAttackSpeed takes nothing returns real
    return KKJN_vel_ataque
endfunction

function JNSetMaxAttackSpeed takes real speed returns nothing
    set KKJN_vel_ataque=speed
endfunction

function JNSetLog takes string MapId,string UserId,string SecretKey,string Character,string Version,string Loging returns string
    return ""
endfunction

function JNSetLogUseType takes string MapId,string UserId,string SecretKey,string Character,string Version,string Loging,string LogType returns string
    return ""
endfunction

function JNMapServerLog takes string MapId,string SecretKey,string Version,string Loging returns string
    return ""
endfunction

function JNMapServerLogUseType takes string MapId,string SecretKey,string Version,string Loging,string LogType returns string
    return ""
endfunction

function JNPublicMapServerLog takes string MapId,string SecretKey,string Version,string Loging returns string
    return ""
endfunction

function JNWriteLog takes string str returns nothing
endfunction

function JNWriteLogReal takes real r returns nothing
endfunction

function JNGetLocalDateTime takes nothing returns string
    //{{KK_SE:KK_JN_DATA}}
    if KKJN_relogio_base>0 then
        return KKJN_DataFormata("yyyy-MM-dd ", KKJN_relogio_base+R2I(TimerGetElapsed(KKJN_relogio)))+KKJN_DataHoraLocal(KKJN_relogio_base+R2I(TimerGetElapsed(KKJN_relogio)))
    endif
    //{{KK_FIMSE:KK_JN_DATA}}
    return ""
endfunction

function JNGetLocalUnixTime takes nothing returns integer
    //{{KK_SE:KK_JN_RELOGIO_LOCAL}}
    if KKJN_relogio_base>0 then
        return KKJN_relogio_base+R2I(TimerGetElapsed(KKJN_relogio))
    endif
    //{{KK_FIMSE:KK_JN_RELOGIO_LOCAL}}
    return 0
endfunction

//{{KK_SE:KK_JN_DATA}}
function KKJN_Dois takes integer n returns string
    if n<10 then
        return "0"+I2S(n)
    endif
    return I2S(n)
endfunction

function KKJN_DiaCivil takes integer y, integer m, integer d returns integer
    local integer yy=y
    local integer mp
    local integer era
    local integer yoe
    local integer doy
    if m<=2 then
        set yy=y-1
        set mp=m+9
    else
        set mp=m-3
    endif
    set era=yy/400
    set yoe=yy-era*400
    set doy=(153*mp+2)/5+d-1
    return era*146097+yoe*365+yoe/4-yoe/100+doy-719468
endfunction

function KKJN_DataFormata takes string fmt, integer t returns string
    local integer dias=t/86400
    local integer seg=t-dias*86400
    local integer z=dias+719468
    local integer era=z/146097
    local integer doe=z-era*146097
    local integer yoe=(doe-doe/1460+doe/36524-doe/146096)/365
    local integer doy=doe-(365*yoe+yoe/4-yoe/100)
    local integer mp=(5*doy+2)/153
    local integer d=doy-(153*mp+2)/5+1
    local integer m=mp+3
    local integer y=yoe+era*400
    local integer h=seg/3600
    local integer n=StringLength(fmt)
    local integer i=0
    local integer j
    local string c
    local string s=""
    local integer v
    if m>12 then
        set m=m-12
        set y=y+1
    endif
    loop
        exitwhen i>=n
        set c=SubString(fmt, i, i+1)
        set j=i+1
        loop
            exitwhen j>=n or SubString(fmt, j, j+1)!=c
            set j=j+1
        endloop
        set v=-1
        if c=="y" then
            if j-i>=4 then
                set s=s+I2S(y)
            else
                set s=s+KKJN_Dois(y-(y/100)*100)
            endif
        elseif c=="M" then
            set v=m
        elseif c=="d" then
            set v=d
        elseif c=="H" then
            set v=h
        elseif c=="h" then
            set v=h-(h/12)*12
            if v==0 then
                set v=12
            endif
        elseif c=="m" then
            set v=(seg-h*3600)/60
        elseif c=="s" then
            set v=seg-(seg/60)*60
        elseif c=="w" then
            set v=KKJN_DiaCivil(y, 1, 1)
            set v=(dias-v+ModuloInteger(v+4, 7))/7+1
        elseif c=="a" then
            if h<12 then
                set s=s+"AM"
            else
                set s=s+"PM"
            endif
        else
            set s=s+SubString(fmt, i, j)
        endif
        if v>=0 then
            if j-i>=2 then
                set s=s+KKJN_Dois(v)
            else
                set s=s+I2S(v)
            endif
        endif
        set i=j
    endloop
    return s
endfunction

function KKJN_DataHoraLocal takes integer t returns string
    local integer h=S2I(KKJN_DataFormata("H", t))
    local string s
    if h<12 then
        set s="오전 "
    else
        set s="오후 "
    endif
    set h=h-(h/12)*12
    if h==0 then
        set h=12
    endif
    return s+I2S(h)+KKJN_DataFormata(":mm:ss", t)
endfunction
//{{KK_FIMSE:KK_JN_DATA}}

function JNServerTime takes string Format returns string
    //{{KK_SE:KK_JN_DATA}}
    if KKJN_relogio_base>0 then
        return KKJN_DataFormata(Format, KKJN_relogio_base+R2I(TimerGetElapsed(KKJN_relogio)))
    endif
    //{{KK_FIMSE:KK_JN_DATA}}
    return ""
endfunction

function JNServerUnixTime takes nothing returns integer
    //{{KK_SE:KK_JN_RELOGIO}}
    if KKJN_relogio_base>0 then
        return KKJN_relogio_base+R2I(TimerGetElapsed(KKJN_relogio))
    endif
    //{{KK_FIMSE:KK_JN_RELOGIO}}
    return 0
endfunction

function JNGetSyncDelay takes nothing returns integer
    return KKJN_atraso
endfunction

function JNSetSyncDelay takes integer delay returns nothing
    if delay<=10 then
        set KKJN_atraso=10
    elseif delay>=550 then
        set KKJN_atraso=550
    else
        set KKJN_atraso=delay
    endif
endfunction

function JNProcessStart takes string fileName,string arguments returns boolean
    return false
endfunction

function JNServerPluginVersion takes nothing returns integer
    //{{KK_SE:KK_JN_PLUGIN}}
    return {{KK_JN_PLUGIN_VER}}
    //{{KK_FIMSE:KK_JN_PLUGIN}}
    return 0
endfunction

function JNCheckNameHack takes string UserId returns boolean
    return false
endfunction

function JNPushReg takes string MapId returns nothing
endfunction

function JNGetPushMessage takes nothing returns string
    return ""
endfunction

function JNReplayReg takes string MapId,string SecretKey,string UserId,string Character,string Loging returns nothing
endfunction

function JNScreenShotReg takes string MapId,string SecretKey,string UserId,string Character,string Loging returns boolean
    return false
endfunction

function JNPublicScreenShotReg takes string MapId,string SecretKey,string UserId,string Character,string Tag,string Loging returns boolean
    return false
endfunction

function JNUseUserRoleItemInfo takes string MapId,string SecretKey,string UserId,string ItemName returns string
    return ""
endfunction

function JNSetSaveCode takes string MapId,string UserId,string SecretKey,string Character,string Code returns string
//{{KK_SE:KK_JN_SAVECODE}}
    local string u
    local string o
    local string b
    if not KKJN_pronto or UserId==null or UserId=="" or Character==null or Character=="" then
        return ""
    endif
    if Code==null then
        set Code=""
    endif
    set u=KKJN_UKey(UserId)
    set o=KKJN_ObjUser(u, "jn_savecode")
    set b=KKJN_BaseUser(u, "jn_savecode")
    call KKJN_LoadOnce(o, b)
    call KKJN_SetFieldS(o, Character, Code)
    call KKJN_SaveObj(o, b)
    return KKJN_SALVO
//{{KK_FIMSE:KK_JN_SAVECODE}}
    return ""
endfunction

function JNGetLoadCode takes string MapId,string UserId,string SecretKey,string Character returns string
//{{KK_SE:KK_JN_SAVECODE}}
    local string u
    local string o
    if not KKJN_pronto or UserId==null or UserId=="" or Character==null or Character=="" then
        return ""
    endif
    set u=KKJN_UKey(UserId)
    set o=KKJN_ObjUser(u, "jn_savecode")
    call KKJN_LoadOnce(o, KKJN_BaseUser(u, "jn_savecode"))
    return KKJN_GetS(o, Character)
//{{KK_FIMSE:KK_JN_SAVECODE}}
    return ""
endfunction
