function DzGetLocale takes nothing returns string
    return BlzGetLocale()
endfunction

function DzGetClientWidth takes nothing returns integer
    return BlzGetLocalClientWidth()
endfunction

function DzGetClientHeight takes nothing returns integer
    return BlzGetLocalClientHeight()
endfunction

function DzSetWar3MapMap takes string map returns nothing
    if map==null or map=="" then
        return
    endif
    call BlzChangeMinimapTerrainTex(map)
endfunction

function EXGetUnitAbilityByIndex takes unit u,integer index returns ability
    return BlzGetUnitAbilityByIndex(u,index)
endfunction

function EXGetAbilityId takes ability abil returns integer
    return BlzGetAbilityId(abil)
endfunction

function SetUnitName takes unit whichUnit,string name returns nothing
    call DzSetUnitName(whichUnit,name)
endfunction

function SetUnitModel takes unit whichUnit,string path returns nothing
    call DzSetUnitModel(whichUnit,path)
endfunction

function DzGetUnitCollisionSize takes unit whichUnit returns real
    if whichUnit==null then
        return 0.0
    endif
    return BlzGetUnitCollisionSize(whichUnit)
endfunction

function DzSetUnitMissileModel takes unit whichUnit,string modelFile returns nothing
    if whichUnit==null or modelFile==null then
        return
    endif
    call BlzSetUnitWeaponStringField(whichUnit,UNIT_WEAPON_SF_ATTACK_PROJECTILE_ART,0,modelFile)
    call BlzSetUnitWeaponStringField(whichUnit,UNIT_WEAPON_SF_ATTACK_PROJECTILE_ART,1,modelFile)
endfunction

function SetUnitMissileModel takes unit whichUnit,string modelFile returns nothing
    call DzSetUnitMissileModel(whichUnit,modelFile)
endfunction

function DzSetEffectScale takes effect e,real scale returns nothing
    if e==null then
        return
    endif
    call BlzSetSpecialEffectScale(e,scale)
endfunction

function DzRemoveEffect takes effect whichEffect returns boolean
    call BlzRemoveEffect(whichEffect)
    return true
endfunction

function DzRemoveEffectTimed takes effect whichEffect,real time returns boolean
    call RemoveEffectAfterTimeBJ(whichEffect,time)
    return true
endfunction

hashtable KKN_fx_alfa = InitHashtable()

function EXSetEffectColor takes effect e,integer argb returns nothing
    local integer b=ModuloInteger(argb,256)
    local integer rest=(argb-b)/256
    local integer g=ModuloInteger(rest,256)
    local integer r
    local integer a
    if e==null then
        return
    endif
    set rest=(rest-g)/256
    set r=ModuloInteger(rest,256)
    set a=ModuloInteger((rest-r)/256,256)
    call BlzSetSpecialEffectColor(e,r,g,b)
    call BlzSetSpecialEffectAlpha(e,a)
    call SaveInteger(KKN_fx_alfa,GetHandleId(e),0,a)
endfunction

function EXSetEffectVisible takes effect e,boolean visible returns nothing
    if e==null then
        return
    endif
    if visible then
        if HaveSavedInteger(KKN_fx_alfa,GetHandleId(e),0) then
            call BlzSetSpecialEffectAlpha(e,LoadInteger(KKN_fx_alfa,GetHandleId(e),0))
        else
            call BlzSetSpecialEffectAlpha(e,255)
        endif
    else
        call BlzSetSpecialEffectAlpha(e,0)
    endif
endfunction

function EXPlayEffectAnimation takes effect e,string animationName,string linkName returns nothing
    if e==null or animationName==null or animationName=="" then
        return
    endif
    call BlzSetSpecialEffectAnimation(e,animationName)
endfunction

function DzFrameIsVisible takes integer frame returns boolean
    local framehandle f=DB_fh(frame)
    if DB_simples_tipo(frame)!=0 then
        return not LoadBoolean(DB_frame_ht, frame, 2)
    endif
    if f==null then
        return false
    endif
    return BlzFrameIsVisible(f)
endfunction

function DzQueueIssueImmediateOrderById takes unit whichUnit,integer order returns boolean
    return BlzQueueImmediateOrderById(whichUnit,order)
endfunction

function DzQueueIssuePointOrderById takes unit whichUnit,integer order,real x,real y returns boolean
    return BlzQueuePointOrderById(whichUnit,order,x,y)
endfunction

function DzQueueIssueTargetOrderById takes unit whichUnit,integer order,widget targetWidget returns boolean
    return BlzQueueTargetOrderById(whichUnit,order,targetWidget)
endfunction

function DzQueueIssueInstantPointOrderById takes unit whichUnit,integer order,real x,real y,widget instantTargetWidget returns boolean
    return BlzQueueInstantPointOrderById(whichUnit,order,x,y,instantTargetWidget)
endfunction

function DzQueueIssueInstantTargetOrderById takes unit whichUnit,integer order,widget targetWidget,widget instantTargetWidget returns boolean
    return BlzQueueInstantTargetOrderById(whichUnit,order,targetWidget,instantTargetWidget)
endfunction

function DzQueueIssueBuildOrderById takes unit whichPeon,integer unitId,real x,real y returns boolean
    return BlzQueueBuildOrderById(whichPeon,unitId,x,y)
endfunction

function DzQueueIssueNeutralImmediateOrderById takes player forWhichPlayer,unit neutralStructure,integer unitId returns boolean
    return BlzQueueNeutralImmediateOrderById(forWhichPlayer,neutralStructure,unitId)
endfunction

function DzQueueIssueNeutralPointOrderById takes player forWhichPlayer,unit neutralStructure,integer unitId,real x,real y returns boolean
    return BlzQueueNeutralPointOrderById(forWhichPlayer,neutralStructure,unitId,x,y)
endfunction

function DzQueueIssueNeutralTargetOrderById takes player forWhichPlayer,unit neutralStructure,integer unitId,widget target returns boolean
    return BlzQueueNeutralTargetOrderById(forWhichPlayer,neutralStructure,unitId,target)
endfunction

function DzQueueGroupImmediateOrderById takes group whichGroup,integer order returns boolean
    local integer i=0
    local boolean ok=false
    if whichGroup==null then
        return false
    endif
    loop
        exitwhen i>=BlzGroupGetSize(whichGroup)
        if BlzQueueImmediateOrderById(BlzGroupUnitAt(whichGroup,i),order) then
            set ok=true
        endif
        set i=i+1
    endloop
    return ok
endfunction

function DzQueueGroupPointOrderById takes group whichGroup,integer order,real x,real y returns boolean
    local integer i=0
    local boolean ok=false
    if whichGroup==null then
        return false
    endif
    loop
        exitwhen i>=BlzGroupGetSize(whichGroup)
        if BlzQueuePointOrderById(BlzGroupUnitAt(whichGroup,i),order,x,y) then
            set ok=true
        endif
        set i=i+1
    endloop
    return ok
endfunction

function DzQueueGroupTargetOrderById takes group whichGroup,integer order,widget targetWidget returns boolean
    local integer i=0
    local boolean ok=false
    if whichGroup==null then
        return false
    endif
    loop
        exitwhen i>=BlzGroupGetSize(whichGroup)
        if BlzQueueTargetOrderById(BlzGroupUnitAt(whichGroup,i),order,targetWidget) then
            set ok=true
        endif
        set i=i+1
    endloop
    return ok
endfunction

function DzUnitOrdersCount takes unit u returns integer
    if u==null then
        return 0
    endif
    return BlzGetUnitOrderCount(u)
endfunction

function DzUnitOrdersClear takes unit u,boolean onlyQueued returns nothing
    if u!=null then
        call BlzUnitClearOrders(u,onlyQueued)
    endif
endfunction

function DzUnitOrdersForceStop takes unit u,boolean clearQueue returns nothing
    if u!=null then
        call BlzUnitForceStopOrder(u,clearQueue)
    endif
endfunction

function DzSetUnitMissileArc takes unit whichUnit,real arc returns nothing
    if whichUnit==null then
        return
    endif
    call BlzSetUnitWeaponRealField(whichUnit,UNIT_WEAPON_RF_ATTACK_PROJECTILE_ARC,0,arc)
    call BlzSetUnitWeaponRealField(whichUnit,UNIT_WEAPON_RF_ATTACK_PROJECTILE_ARC,1,arc)
endfunction

function DzSetUnitMissileSpeed takes unit whichUnit,real speed returns nothing
    if whichUnit==null then
        return
    endif
    call BlzSetUnitWeaponRealField(whichUnit,UNIT_WEAPON_RF_ATTACK_PROJECTILE_SPEED,0,speed)
    call BlzSetUnitWeaponRealField(whichUnit,UNIT_WEAPON_RF_ATTACK_PROJECTILE_SPEED,1,speed)
endfunction

function DzSetUnitMissileHoming takes unit whichUnit,boolean enable returns nothing
    if whichUnit==null then
        return
    endif
    call BlzSetUnitWeaponBooleanField(whichUnit,UNIT_WEAPON_BF_ATTACK_PROJECTILE_HOMING_ENABLED,0,enable)
    call BlzSetUnitWeaponBooleanField(whichUnit,UNIT_WEAPON_BF_ATTACK_PROJECTILE_HOMING_ENABLED,1,enable)
endfunction

function DzRemovePlayerTechResearched takes player whichPlayer,integer techid,integer removelevels returns nothing
    if whichPlayer!=null then
        call BlzDecPlayerTechResearched(whichPlayer,techid,removelevels)
    endif
endfunction

function DzSetEffectTeamColor takes effect whichHandle,integer playerId returns nothing
    if whichHandle==null or playerId<0 or playerId>=bj_MAX_PLAYER_SLOTS then
        return
    endif
    call BlzSetSpecialEffectColorByPlayer(whichHandle,Player(playerId))
endfunction

function DzExecuteFunc takes string xfuncName returns nothing
    if xfuncName!=null and xfuncName!="" then
        call ExecuteFunc(xfuncName)
    endif
endfunction

function DzFrameGetWidth takes integer frame returns real
    local framehandle f=DB_fh(frame)
    if f!=null then
        return BlzFrameGetWidth(f)
    endif
    return 0.0
endfunction

function DzFrameGetChildrenCount takes integer frame returns integer
    local framehandle f=DB_fh(frame)
    if f==null or DB_simples_tipo(frame)!=0 then
        return 0
    endif
    return BlzFrameGetChildrenCount(f)
endfunction

function DzFrameGetChild takes integer frame,integer index returns integer
    local framehandle f=DB_fh(frame)
    if f==null or DB_simples_tipo(frame)!=0 or index<0 then
        return 0
    endif
    return DB_fid(BlzFrameGetChild(f,index))
endfunction

function DzSimpleFrameShow takes integer frame,boolean enable returns nothing
    call DzFrameShow(frame,enable)
endfunction

function DzSimpleFrameIsVisible takes integer frame returns boolean
    local framehandle f=DB_fh(frame)
    if DB_simples_tipo(frame)!=0 then
        return not LoadBoolean(DB_frame_ht, frame, 2)
    endif
    if f==null then
        return false
    endif
    return BlzFrameIsVisible(f)
endfunction
