function IsReplayMode takes nothing returns boolean
    return false
endfunction

string KKN_qcb_nome = ""

function KKN_qcb_tique takes nothing returns nothing
    if KKN_qcb_nome!="" then
        call ExecuteFunc(KKN_qcb_nome)
    endif
endfunction

function DzFrameSetUpdateCallback takes string xfunc returns nothing
    if xfunc==null or xfunc=="" then
        if DB_quadro_pode_limpar() then
            set KKN_qcb_nome=""
            call DzFrameSetUpdateCallbackByCode(null)
        endif
        return
    endif
    set KKN_qcb_nome=xfunc
    call DzFrameSetUpdateCallbackByCode(function KKN_qcb_tique)
endfunction

function DzUnlockOpCodeLimit takes boolean enable returns nothing
endfunction

function DzUnlockBlpSizeLimit takes boolean enable returns nothing
endfunction

function DzFixUnitEventMemoryLeak takes nothing returns nothing
endfunction

function DzToggleFPS takes boolean show returns nothing
endfunction

function DzEnableHashtableSetNull takes boolean is_enable returns nothing
endfunction

function GetMouseVectorX takes nothing returns real
    return BlzPixelToFrameX(BlzGetMouseScreenPosX())/0.8*1024.0
endfunction

function GetMouseVectorY takes nothing returns real
    return BlzPixelToFrameY(BlzGetMouseScreenPosY())/0.6*768.0
endfunction

group KKN_gc_tmp=CreateGroup()
integer KKN_gc_n=0

function KKN_gc_conta takes nothing returns nothing
    set KKN_gc_n=KKN_gc_n+1
    call GroupAddUnit(KKN_gc_tmp,GetEnumUnit())
endfunction

function DzGroupGetCount takes group g returns integer
    local integer n=BlzGroupGetSize(g)
    if n==0 then
        return 0
    endif
    set KKN_gc_n=0
    call ForGroup(g,function KKN_gc_conta)
    if KKN_gc_n<n then
        call GroupClear(g)
        call BlzGroupAddGroupFast(KKN_gc_tmp,g)
    endif
    call GroupClear(KKN_gc_tmp)
    return KKN_gc_n
endfunction

function DzGroupGetUnitAt takes group g,integer index returns unit
    return BlzGroupUnitAt(g,index)
endfunction

location KKN_tz_ponto=Location(0.0,0.0)

function DzGetTerrainZ takes real x,real y returns real
    if DB_z_w>=2 and DB_z_h>=2 then
        return KK_z(x,y)
    endif
    call MoveLocation(KKN_tz_ponto,x,y)
    return GetLocationZ(KKN_tz_ponto)
endfunction

function DzSetUnitAbilityEnable takes unit u,integer abil_id returns boolean
    if u==null or GetUnitAbilityLevel(u,abil_id)<=0 then
        return false
    endif
    call BlzUnitDisableAbility(u,abil_id,false,false)
    return true
endfunction

function DzSetUnitAbilityDisable takes unit u,integer abil_id returns boolean
    if u==null or GetUnitAbilityLevel(u,abil_id)<=0 then
        return false
    endif
    call BlzUnitDisableAbility(u,abil_id,true,false)
    return true
endfunction

function DzSetUnitSelectScale takes unit Unit,real scale returns nothing
    call BlzSetUnitRealField(Unit,UNIT_RF_SELECTION_SCALE,scale)
endfunction

function DzPositionCanPlaceAround takes real x,real y,real collision_size,integer collision_type returns boolean
    return not IsTerrainPathable(x,y,PATHING_TYPE_WALKABILITY)
endfunction

function DzUnitCanPlaceAround takes widget obj,real x,real y returns boolean
    return not IsTerrainPathable(x,y,PATHING_TYPE_WALKABILITY)
endfunction

function KKN_vinc_modelo takes effect e returns string
    local string m=LoadStr(DB_ef_ht,GetHandleId(e),2)
    if m==null or m=="" then
        set m=LoadStr(DB_ef_ht,GetHandleId(e),1)
    endif
    return m
endfunction

function DzUnbindEffect takes effect whichEffect returns nothing
    local effect c
    local integer i
    if whichEffect==null or DB_ef_ht==null then
        return
    endif
    set c=LoadEffectHandle(DB_ef_ht,GetHandleId(whichEffect),3)
    if c!=null then
        call DestroyEffect(c)
        call RemoveSavedHandle(DB_ef_ht,GetHandleId(whichEffect),3)
        set i=DB_ef_idx(whichEffect)
        if i<0 then
            call BlzSetSpecialEffectAlpha(whichEffect,255)
        elseif DB_ef_car[i]==null then
            call BlzSetSpecialEffectAlpha(whichEffect,DB_ef_alfa[i])
        endif
    endif
    set c=null
endfunction

function DzBindEffect takes widget parent,string attachPoint,effect whichEffect returns nothing
    local string mdl
    local effect c
    local integer k
    if whichEffect==null or parent==null or DB_ef_ht==null then
        return
    endif
    call DzUnbindEffect(whichEffect)
    set mdl=KKN_vinc_modelo(whichEffect)
    if mdl==null or mdl=="" then
        return
    endif
    set k=DB_ef_idx(whichEffect)
    //{{KK_SE:KK_FX_LOCAL}}
    set mdl=KK_fx_m_vaga(mdl,k)
    //{{KK_FIMSE:KK_FX_LOCAL}}
    set c=AddSpecialEffectTarget(mdl,parent,attachPoint)
    call BlzSetSpecialEffectScale(c,BlzGetSpecialEffectScale(whichEffect))
    if k>=0 then
        call BlzSetSpecialEffectAlpha(c,DB_ef_alfa[k])
    endif
    call BlzSetSpecialEffectAlpha(whichEffect,0)
    call SaveEffectHandle(DB_ef_ht,GetHandleId(whichEffect),3,c)
    set c=null
endfunction

function DzSetEffectAttachedModelScale takes effect whichEffect,real scaleX,real scaleY,real scaleZ returns boolean
    local effect c
    if whichEffect==null or DB_ef_ht==null then
        return false
    endif
    set c=LoadEffectHandle(DB_ef_ht,GetHandleId(whichEffect),3)
    if c==null then
        return false
    endif
    call BlzSetSpecialEffectMatrixScale(c,scaleX,scaleY,scaleZ)
    set c=null
    return true
endfunction

function DzUnitGetLevel takes unit whichUnit returns integer
    return GetUnitLevel(whichUnit)
endfunction

function KKN_txt takes string s returns string
    if s==null then
        return ""
    endif
    return s
endfunction

function KKN_txt_caixa takes string s,boolean caseSensitive returns string
    if s==null then
        return ""
    endif
    if caseSensitive then
        return s
    endif
    return StringCase(s,false)
endfunction

function KKN_txt_acha takes string s,string w,integer off returns integer
    local integer n=StringLength(s)
    local integer m=StringLength(w)
    local integer i=off
    if off<0 or off>n then
        return -1
    endif
    loop
        exitwhen i+m>n
        if SubString(s,i,i+m)==w then
            return i
        endif
        set i=i+1
    endloop
    return -1
endfunction

function KKN_txt_no_conjunto takes string c,string w returns boolean
    local integer m=StringLength(w)
    local integer j=0
    loop
        exitwhen j>=m
        if SubString(w,j,j+1)==c then
            return true
        endif
        set j=j+1
    endloop
    return false
endfunction

function KKN_txt_primeiro takes string s,string w,integer off,boolean dentro returns integer
    local integer n=StringLength(s)
    local integer i=off
    if off<0 then
        return -1
    endif
    loop
        exitwhen i>=n
        if KKN_txt_no_conjunto(SubString(s,i,i+1),w)==dentro then
            return i
        endif
        set i=i+1
    endloop
    return -1
endfunction

function KKN_txt_ultimo takes string s,string w,integer off,boolean dentro returns integer
    local integer i=StringLength(s)-1
    if off>=0 and off<i then
        set i=off
    endif
    loop
        exitwhen i<0
        if KKN_txt_no_conjunto(SubString(s,i,i+1),w)==dentro then
            return i
        endif
        set i=i-1
    endloop
    return -1
endfunction

function KKN_txt_branco takes string c returns boolean
    return c==" " or c=="\t" or c=="\n" or c=="\r"
endfunction

function DzStringContains takes string s,string whichString,boolean caseSensitive returns boolean
    if s==null or whichString==null then
        return false
    endif
    return KKN_txt_acha(KKN_txt_caixa(s,caseSensitive),KKN_txt_caixa(whichString,caseSensitive),0)>=0
endfunction

function DzStringFind takes string s,string whichString,integer off,boolean caseSensitive returns integer
    return KKN_txt_acha(KKN_txt_caixa(s,caseSensitive),KKN_txt_caixa(whichString,caseSensitive),off)
endfunction

function DzStringFindFirstOf takes string s,string whichString,integer off,boolean caseSensitive returns integer
    return KKN_txt_primeiro(KKN_txt_caixa(s,caseSensitive),KKN_txt_caixa(whichString,caseSensitive),off,true)
endfunction

function DzStringFindFirstNotOf takes string s,string whichString,integer off,boolean caseSensitive returns integer
    return KKN_txt_primeiro(KKN_txt_caixa(s,caseSensitive),KKN_txt_caixa(whichString,caseSensitive),off,false)
endfunction

function DzStringFindLastOf takes string s,string whichString,integer off,boolean caseSensitive returns integer
    return KKN_txt_ultimo(KKN_txt_caixa(s,caseSensitive),KKN_txt_caixa(whichString,caseSensitive),off,true)
endfunction

function DzStringFindLastNotOf takes string s,string whichString,integer off,boolean caseSensitive returns integer
    return KKN_txt_ultimo(KKN_txt_caixa(s,caseSensitive),KKN_txt_caixa(whichString,caseSensitive),off,false)
endfunction

function DzStringTrimLeft takes string s returns string
    local integer n
    local integer i=0
    set s=KKN_txt(s)
    set n=StringLength(s)
    loop
        exitwhen i>=n or not KKN_txt_branco(SubString(s,i,i+1))
        set i=i+1
    endloop
    return SubString(s,i,n)
endfunction

function DzStringTrimRight takes string s returns string
    local integer n
    set s=KKN_txt(s)
    set n=StringLength(s)
    loop
        exitwhen n<=0 or not KKN_txt_branco(SubString(s,n-1,n))
        set n=n-1
    endloop
    return SubString(s,0,n)
endfunction

function DzStringTrim takes string s returns string
    return DzStringTrimRight(DzStringTrimLeft(s))
endfunction

function DzStringReverse takes string s returns string
    local string r=""
    local integer i
    set s=KKN_txt(s)
    set i=StringLength(s)
    loop
        exitwhen i<=0
        set r=r+SubString(s,i-1,i)
        set i=i-1
    endloop
    return r
endfunction

function DzStringReplace takes string s,string whichString,string replaceWith,boolean caseSensitive returns string
    local string a
    local string w
    local string r=""
    local integer m
    local integer i=0
    local integer k
    set s=KKN_txt(s)
    set replaceWith=KKN_txt(replaceWith)
    set a=KKN_txt_caixa(s,caseSensitive)
    set w=KKN_txt_caixa(whichString,caseSensitive)
    set m=StringLength(w)
    if m==0 then
        return s
    endif
    loop
        set k=KKN_txt_acha(a,w,i)
        exitwhen k<0
        set r=r+SubString(s,i,k)+replaceWith
        set i=k+m
    endloop
    return r+SubString(s,i,StringLength(s))
endfunction

function DzStringInsert takes string s,integer whichPosition,string whichString returns string
    local integer n
    set s=KKN_txt(s)
    set n=StringLength(s)
    if whichPosition<0 then
        set whichPosition=0
    elseif whichPosition>n then
        set whichPosition=n
    endif
    return SubString(s,0,whichPosition)+KKN_txt(whichString)+SubString(s,whichPosition,n)
endfunction

function DzBitXor takes integer a,integer b returns integer
    return DB_bit_op(a,b,3)
endfunction

function DzBitNot takes integer i returns integer
    return -1-i
endfunction

function BitNot takes integer x returns integer
    return -1-x
endfunction

function DzBitShiftRight takes integer i,integer bitsToShift returns integer
    local integer r=ModuloInteger(bitsToShift,32)
    local integer k=0
    local boolean neg=i<0
    if r==0 then
        return i
    endif
    if neg then
        set i=i+2147483647+1
    endif
    loop
        exitwhen k>=r
        set i=i/2
        set k=k+1
    endloop
    if neg then
        set i=i+DzBitShiftLeft(1,31-r)
    endif
    return i
endfunction

function DzBitGetByte takes integer i,integer byteIndex returns integer
    return ModuloInteger(DzBitShiftRight(i,ModuloInteger(byteIndex*8,32)),256)
endfunction

function DzBitSetByte takes integer i,integer byteIndex,integer byteValue returns integer
    local integer d=ModuloInteger(byteIndex*8,32)
    set i=i-DzBitShiftLeft(DzBitGetByte(i,byteIndex),d)
    return DB_bit_op(i,DzBitShiftLeft(byteValue,d),2)
endfunction

function DzBitToInt takes integer b1,integer b2,integer b3,integer b4 returns integer
    local integer h=ModuloInteger(b4,256)
    local integer baixo=ModuloInteger(b1,256)+ModuloInteger(b2,256)*256+ModuloInteger(b3,256)*65536
    if h>=128 then
        set h=h-256
    endif
    return baixo+h*16777216
endfunction
