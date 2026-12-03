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
