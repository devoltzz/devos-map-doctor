//{{KK_SE:KK_UI_BOTOES}}
//@GLOBALS
hashtable DB_ui_botoes=InitHashtable()
boolean DB_ui_botoes_ok=false
//@ENDGLOBALS

function DB_ui_e_botao takes string nome returns boolean
    local string lista="{{KK_UI_BOTOES_1}}"+"{{KK_UI_BOTOES_2}}"+"{{KK_UI_BOTOES_3}}"+"{{KK_UI_BOTOES_4}}"+"{{KK_UI_BOTOES_5}}"+"{{KK_UI_BOTOES_6}}"+"{{KK_UI_BOTOES_7}}"+"{{KK_UI_BOTOES_8}}"
    local integer i=0
    local integer n
    local integer ini=0
    if not DB_ui_botoes_ok then
        set DB_ui_botoes_ok=true
        set n=StringLength(lista)
        loop
            exitwhen i>n
            if i==n or SubString(lista, i, i+1)=="|" then
                if i>ini then
                    call SaveBoolean(DB_ui_botoes, 0, StringHash(SubString(lista, ini, i)), true)
                endif
                set ini=i+1
            endif
            set i=i+1
        endloop
    endif
    return LoadBoolean(DB_ui_botoes, 0, StringHash(nome))
endfunction
//{{KK_FIMSE:KK_UI_BOTOES}}

function DzCreateFrame takes string frame,integer parent,integer id returns integer
    local framehandle p=DB_fh(parent)
    local framehandle f
    //{{KK_SE:KK_UI_BOTOES}}
    local integer nid
    //{{KK_FIMSE:KK_UI_BOTOES}}
    if p==null then
        set p=DB_fh(DzGetGameUI())
    endif
    if frame==null or p==null then
        return 0
    endif
    //{{KK_SE:KK_UI_NOMES_CTX}}
    call DB_nomes_ctx(id)
    //{{KK_FIMSE:KK_UI_NOMES_CTX}}
    //{{KK_SE:KK_UI_NOMES}}
    call DB_nomes_arma()
    //{{KK_FIMSE:KK_UI_NOMES}}
    //{{KK_SE:KK_UI_LARGA}}
    if DB_fh(parent)==null then
        set parent=DzGetGameUI()
    endif
    set p=DB_larga_pai(parent, p)
    //{{KK_FIMSE:KK_UI_LARGA}}
    set f=BlzCreateFrame(frame, p, 0, id)
    if f==null then
        return 0
    endif
    //{{KK_SE:KK_UI_LARGA}}
    call DB_larga_fdf(f, frame)
    //{{KK_FIMSE:KK_UI_LARGA}}
    //{{KK_SE:KK_UI_IGUAL}}
    if DB_ui_ht!=null then
        call SaveInteger(DB_ui_ht, DB_fid(f), DB_UI_IG_PAI, parent)
    endif
    //{{KK_FIMSE:KK_UI_IGUAL}}
    //{{KK_SE:KK_UI_BOTOES}}
    if DB_ui_e_botao(frame) then
        set nid=DB_ui_nosso(DB_fid(f))
        call DB_ui_ht_ok()
        call SaveBoolean(DB_ui_ht, nid, 2, true)
        call SaveBoolean(DB_ui_ht, nid, DB_UI_SD_PODE, true)
        call DB_ui_foco(f, nid)
        call DB_ui_roda_registra(f, nid)
        return nid
    endif
    //{{KK_FIMSE:KK_UI_BOTOES}}
    return DB_ui_nosso(DB_fid(f))
endfunction

function DzCreateSimpleFrame takes string frame,integer parent,integer id returns integer
    local framehandle p=DB_fh(parent)
    local framehandle f
    if p==null then
        set p=DB_fh(DzGetGameUI())
    endif
    if frame==null or p==null then
        return 0
    endif
    //{{KK_SE:KK_UI_NOMES_CTX}}
    call DB_nomes_ctx(id)
    //{{KK_FIMSE:KK_UI_NOMES_CTX}}
    //{{KK_SE:KK_UI_NOMES}}
    call DB_nomes_arma()
    //{{KK_FIMSE:KK_UI_NOMES}}
    set f=BlzCreateSimpleFrame(frame, p, id)
    if f==null then
        set f=BlzCreateFrame(frame, p, 0, id)
    endif
    if f==null then
        return 0
    endif
    return DB_ui_nosso(DB_fid(f))
endfunction

function DzFrameFindByName takes string name,integer id returns integer
    //{{KK_SE:KK_UI_FORA}}
    local integer fora=0
    //{{KK_FIMSE:KK_UI_FORA}}
    if name==null or name=="" then
        return 0
    endif
    //{{KK_SE:KK_UI_FORA}}
    if id==0 and DB_ui_ht!=null and SubString(name, 0, 15)=="SimpleInfoPanel" then
        if name=="SimpleInfoPanelUnitDetail" then
            set fora=10
        elseif name=="SimpleInfoPanelBuildingDetail" then
            set fora=11
        elseif name=="SimpleInfoPanelItemDetail" then
            set fora=12
        elseif name=="SimpleInfoPanelDestructableDetail" then
            set fora=13
        elseif name=="SimpleInfoPanelCargoDetail" then
            set fora=14
        endif
        if fora!=0 and DB_fid(BlzGetFrameByName(name, 0))!=0 then
            call SaveInteger(DB_ui_ht, DB_fid(BlzGetFrameByName(name, 0)), DB_FORA_TIPO, fora)
        endif
    endif
    //{{KK_FIMSE:KK_UI_FORA}}
    //{{KK_SE:KK_UI_CAIXA}}
    if DB_caixa_nome(name) then
        call DB_caixa_registra(BlzGetFrameByName(name, id))
    endif
    //{{KK_FIMSE:KK_UI_CAIXA}}
    //{{KK_SE:KK_UI_MSG}}
    if id==0 and name=="ConsoleUI" and DB_msg_console==null then
        set DB_msg_console=BlzGetFrameByName(name, id)
    endif
    //{{KK_FIMSE:KK_UI_MSG}}
    return DB_fid(BlzGetFrameByName(name, id))
endfunction

function DzSimpleFrameFindByName takes string name,integer id returns integer
    //{{KK_SE:KK_UI_PAINEL}}
    local integer f=DzFrameFindByName(name, id)
    call DB_painel_grava(f, name, id)
    return f
    //{{KK_FIMSE:KK_UI_PAINEL}}
    return DzFrameFindByName(name, id)
endfunction

function DzSimpleFontStringFindByName takes string name,integer id returns integer
    //{{KK_SE:KK_UI_PAINEL}}
    local integer f=DzFrameFindByName(name, id)
    call DB_painel_grava(f, name, id)
    return DB_simples_marca(f, 1)
    //{{KK_FIMSE:KK_UI_PAINEL}}
    return DB_simples_marca(DzFrameFindByName(name, id), 1)
endfunction

function DzSimpleTextureFindByName takes string name,integer id returns integer
    //{{KK_SE:KK_UI_PAINEL}}
    local integer f=DzFrameFindByName(name, id)
    call DB_painel_grava(f, name, id)
    return DB_simples_marca(f, 2)
    //{{KK_FIMSE:KK_UI_PAINEL}}
    return DB_simples_marca(DzFrameFindByName(name, id), 2)
endfunction

function DzFrameGetHeroHPBar takes integer buttonId returns integer
    return DB_origin(ORIGIN_FRAME_HERO_HP_BAR, buttonId)
endfunction

function DzFrameGetUpperButtonBarButton takes integer buttonId returns integer
    local integer id
    //{{KK_SE:KK_UI_SISTEMA}}
    if buttonId==0 then
        set id=DB_origin(ORIGIN_FRAME_SYSTEM_BUTTON, 3)
        if DB_fh(id)==null then
            return DB_fid(BlzGetFrameByName("UpperButtonBarQuestsButton", 0))
        endif
        return id
    elseif buttonId==1 then
        set id=DB_origin(ORIGIN_FRAME_SYSTEM_BUTTON, 0)
        if DB_fh(id)==null then
            return DB_fid(BlzGetFrameByName("UpperButtonBarMenuButton", 0))
        endif
        return id
    elseif buttonId==2 then
        set id=DB_origin(ORIGIN_FRAME_SYSTEM_BUTTON, 1)
        if DB_fh(id)==null then
            return DB_fid(BlzGetFrameByName("UpperButtonBarAlliesButton", 0))
        endif
        return id
    elseif buttonId==3 then
        set id=DB_origin(ORIGIN_FRAME_SYSTEM_BUTTON, 2)
        if DB_fh(id)==null then
            return DB_fid(BlzGetFrameByName("UpperButtonBarChatButton", 0))
        endif
        return id
    endif
    //{{KK_FIMSE:KK_UI_SISTEMA}}
    return DB_origin(ORIGIN_FRAME_SYSTEM_BUTTON, buttonId)
endfunction

function DzFrameGetChatMessage takes nothing returns integer
    //{{KK_SE:KK_UI_MSG}}
    return DB_msg_marca(DB_origin(ORIGIN_FRAME_CHAT_MSG, 0))
    //{{KK_FIMSE:KK_UI_MSG}}
    return DB_origin(ORIGIN_FRAME_CHAT_MSG, 0)
endfunction

function DzFrameGetUnitMessage takes nothing returns integer
    //{{KK_SE:KK_UI_MSG}}
    return DB_msg_marca(DB_origin(ORIGIN_FRAME_UNIT_MSG, 0))
    //{{KK_FIMSE:KK_UI_MSG}}
    return DB_origin(ORIGIN_FRAME_UNIT_MSG, 0)
endfunction

function DzFrameGetTopMessage takes nothing returns integer
    //{{KK_SE:KK_UI_MSG}}
    return DB_msg_marca(DB_origin(ORIGIN_FRAME_TOP_MSG, 0))
    //{{KK_FIMSE:KK_UI_MSG}}
    return DB_origin(ORIGIN_FRAME_TOP_MSG, 0)
endfunction

function DB_ui_nativa_esconde takes nothing returns nothing
    local framehandle ui
    local framehandle dz
    local framehandle f
    call BlzEnableUIAutoPosition(false)
    set f=BlzGetFrameByName("ConsoleBottomBar", 0)
    if f!=null then
        call BlzFrameSetVisible(f, false)
    endif
    set f=BlzGetFrameByName("ConsoleTopBar", 0)
    if f!=null then
        call BlzFrameSetVisible(f, false)
    endif
    set f=BlzGetFrameByName("ResourceBarFrame", 0)
    if f!=null then
        call BlzFrameSetVisible(f, false)
    endif
    set f=BlzGetFrameByName("CommandBarFrame", 0)
    if f!=null then
        call BlzFrameSetVisible(f, false)
    endif
    set f=BlzGetFrameByName("SimpleInventoryBar", 0)
    if f!=null then
        call BlzFrameSetVisible(f, false)
    endif
    set f=BlzGetFrameByName("SimpleInventoryCover", 0)
    if f!=null then
        call BlzFrameSetVisible(f, false)
    endif
    set f=BlzGetFrameByName("ConsoleUIBackdrop", 0)
    if f!=null then
        call BlzFrameSetSize(f, 0.0, 0.0001)
    endif
    set ui=BlzGetFrameByName("ConsoleUI", 0)
    if ui!=null and BlzFrameGetChildrenCount(ui)>5 then
        set dz=BlzFrameGetChild(ui, 5)
        if dz!=null and BlzFrameGetChildrenCount(dz)==0 and BlzFrameGetWidth(dz)>0.15 and BlzFrameGetWidth(dz)<0.2 then
            call BlzFrameSetVisible(dz, false)
            call BlzFrameClearAllPoints(dz)
            call BlzFrameSetSize(dz, 0.0001, 0.0001)
            call BlzFrameSetAbsPoint(dz, FRAMEPOINT_TOPRIGHT, -0.5, -0.5)
        endif
    endif
    set f=BlzGetOriginFrame(ORIGIN_FRAME_MINIMAP, 0)
    if f!=null then
        set dz=BlzFrameGetParent(f)
        if dz!=null and BlzFrameGetChildrenCount(dz)>0 then
            set ui=BlzFrameGetChild(dz, 0)
            if ui!=null and ui!=f then
                call BlzFrameSetVisible(ui, false)
            endif
        endif
    endif
    set dz=null
    set ui=null
    set f=null
endfunction

function DzFrameHideInterface takes nothing returns nothing
    set DB_ui_escondida=true
    call BlzHideOriginFrames(true)
    call DB_ui_nativa_esconde()
endfunction

function DzFrameEditBlackBorders takes real upperHeight,real bottomHeight returns nothing
    //{{KK_SE:KK_UI_BORDAS}}
    if bottomHeight<=0.0 then
        set DB_bordas_zero=true
        call DB_bordas_aplica()
    endif
    //{{KK_FIMSE:KK_UI_BORDAS}}
endfunction

function DzClickFrame takes integer frame returns nothing
    local framehandle f=DB_fh(frame)
    if f!=null then
        call BlzFrameClick(f)
    endif
endfunction

function DzFrameCageMouse takes integer frame,boolean enable returns nothing
    local framehandle f=DB_fh(frame)
    if f!=null then
        call BlzFrameCageMouse(f, enable)
    endif
endfunction

function DzFrameSetFocus takes integer frame,boolean enable returns boolean
    local framehandle f=DB_fh(frame)
    if f==null then
        return false
    endif
    call BlzFrameSetFocus(f, enable)
    return true
endfunction

function DzFrameGetAlpha takes integer frame returns integer
    local framehandle f=DB_fh(frame)
    if f==null then
        return 0
    endif
    return BlzFrameGetAlpha(f)
endfunction

function DzFrameGetName takes integer frame returns string
    local framehandle f=DB_fh(frame)
    if f==null then
        return ""
    endif
    return BlzFrameGetName(f)
endfunction

function DzFrameGetText takes integer frame returns string
    local framehandle f=DB_fh(frame)
    if f==null then
        return ""
    endif
    return BlzFrameGetText(f)
endfunction

function DzFrameGetTextSizeLimit takes integer frame returns integer
    local framehandle f=DB_fh(frame)
    if f==null then
        return 0
    endif
    return BlzFrameGetTextSizeLimit(f)
endfunction

function DzFrameGetValue takes integer frame returns real
    local framehandle f=DB_fh(frame)
    if f==null then
        return 0.0
    endif
    return BlzFrameGetValue(f)
endfunction

function DzFrameSetMinMaxValue takes integer frame,real minValue,real maxValue returns nothing
    local framehandle f=DB_fh(frame)
    if f!=null then
        call BlzFrameSetMinMaxValue(f, minValue, maxValue)
    endif
endfunction

function DzFrameSetParent takes integer frame,integer parent returns nothing
    local framehandle f=DB_fh(frame)
    local framehandle p=DB_fh(parent)
    if DB_simples_tipo(frame)!=0 then
        return
    endif
    if f!=null and p!=null then
        //{{KK_SE:KK_UI_IGUAL}}
        if DB_ui_ht!=null and LoadBoolean(DB_ui_ht, frame, DB_UI_NOSSO) then
            if LoadInteger(DB_ui_ht, frame, DB_UI_IG_PAI)==parent then
                return
            endif
            call SaveInteger(DB_ui_ht, frame, DB_UI_IG_PAI, parent)
        endif
        //{{KK_FIMSE:KK_UI_IGUAL}}
        call BlzFrameSetParent(f, p)
    endif
endfunction

function DzFrameSetPriority takes integer frame,integer priority returns nothing
    local framehandle f=DB_fh(frame)
    local integer a=255
    if DB_simples_tipo(frame)!=0 then
        return
    endif
    if f!=null then
        set a=BlzFrameGetAlpha(f)
        call BlzFrameSetLevel(f, priority)
        if a<255 then
            call BlzFrameSetAlpha(f, a)
        endif
        set f=null
    endif
endfunction

function DzFrameSetStepValue takes integer frame,real step returns nothing
    local framehandle f=DB_fh(frame)
    if f!=null then
        call BlzFrameSetStepSize(f, step)
    endif
endfunction

function DzFrameSetTextColor takes integer frame,integer color returns nothing
    local framehandle f=DB_fh(frame)
    if f!=null then
        //{{KK_SE:KK_UI_IGUAL}}
        if DB_ui_ht!=null and LoadBoolean(DB_ui_ht, frame, DB_UI_NOSSO) then
            if HaveSavedInteger(DB_ui_ht, frame, DB_UI_IG_COR) and LoadInteger(DB_ui_ht, frame, DB_UI_IG_COR)==color then
                return
            endif
            call SaveInteger(DB_ui_ht, frame, DB_UI_IG_COR, color)
        endif
        //{{KK_FIMSE:KK_UI_IGUAL}}
        call BlzFrameSetTextColor(f, color)
    endif
endfunction

function DzFrameSetTextSizeLimit takes integer frame,integer size returns nothing
    local framehandle f=DB_fh(frame)
    if f!=null then
        call BlzFrameSetTextSizeLimit(f, size)
    endif
endfunction

function DzFrameSetTooltip takes integer frame,integer tooltip returns nothing
    local framehandle f=DB_fh(frame)
    local framehandle t=DB_fh(tooltip)
    if f!=null and t!=null then
        //{{KK_SE:KK_UI_IGUAL}}
        if DB_ui_ht!=null then
            call SaveBoolean(DB_ui_ht, tooltip, DB_UI_IG_DICA, true)
        endif
        //{{KK_FIMSE:KK_UI_IGUAL}}
        //{{KK_SE:KK_UI_HOVER_SONDA}}
        if DB_ui_ht!=null then
            call SaveInteger(DB_ui_ht, frame, DB_UI_SD_DICA, tooltip)
            if LoadInteger(DB_ui_ht, frame, DB_UI_SD_IDX)>0 then
                call SaveBoolean(DB_ui_ht, frame, DB_UI_SD_AUTOR, true)
                call BlzFrameSetVisible(t, false)
                return
            endif
        endif
        //{{KK_FIMSE:KK_UI_HOVER_SONDA}}
        call BlzFrameSetTooltip(f, t)
    endif
endfunction

function DzFrameSetValue takes integer frame,real value returns nothing
    local framehandle f=DB_fh(frame)
    if f!=null then
        call BlzFrameSetValue(f, value)
    endif
endfunction

function DzFrameSetVertexColor takes integer frame,integer color returns nothing
    local framehandle f=DB_fh(frame)
    if f!=null then
        //{{KK_SE:KK_UI_IGUAL}}
        if DB_ui_ht!=null and LoadBoolean(DB_ui_ht, frame, DB_UI_NOSSO) then
            if HaveSavedInteger(DB_ui_ht, frame, DB_UI_IG_VTX) and LoadInteger(DB_ui_ht, frame, DB_UI_IG_VTX)==color then
                return
            endif
            call SaveInteger(DB_ui_ht, frame, DB_UI_IG_VTX, color)
        endif
        //{{KK_FIMSE:KK_UI_IGUAL}}
        call BlzFrameSetVertexColor(f, color)
    endif
endfunction

function BitAnd takes integer x,integer y returns integer
    return BlzBitAnd(x, y)
endfunction

function BitOr takes integer x,integer y returns integer
    return BlzBitOr(x, y)
endfunction

function BitXor takes integer x,integer y returns integer
    return BlzBitXor(x, y)
endfunction

function BitShiftL takes integer x,integer y returns integer
    return DzBitShiftLeft(x, y)
endfunction

function BitShiftR takes integer x,integer y returns integer
    local integer resto=y-y/32*32
    local integer k=0
    if resto<0 then
        set resto=resto+32
    endif
    loop
        exitwhen k>=resto
        if x>=0 then
            set x=x/2
        else
            set x=(x-1)/2
        endif
        set k=k+1
    endloop
    return x
endfunction

function EXSetAbilityString takes integer abilcode,integer level,integer data_type,string value returns boolean
    local integer lv=level-1
    if value==null then
        set value=""
    endif
    if lv<0 then
        set lv=0
    endif
    if data_type==204 then
        call BlzSetAbilityIcon(abilcode, value)
    elseif data_type==215 then
        call BlzSetAbilityTooltip(abilcode, value, lv)
    elseif data_type==218 then
        call BlzSetAbilityExtendedTooltip(abilcode, value, lv)
    elseif data_type==214 then
        call BlzSetAbilityResearchTooltip(abilcode, value, lv)
    elseif data_type==217 then
        call BlzSetAbilityResearchExtendedTooltip(abilcode, value, lv)
    elseif data_type==216 then
        call BlzSetAbilityActivatedTooltip(abilcode, value, lv)
    elseif data_type==219 then
        call BlzSetAbilityActivatedExtendedTooltip(abilcode, value, lv)
    elseif data_type==220 then
        call BlzSetAbilityActivatedIcon(abilcode, value)
    else
        return false
    endif
    return true
endfunction
//{{KK_SE:KK_CMD_ATAQUE}}

//@GLOBALS
hashtable DB_cmd_atk=null
//@ENDGLOBALS

function DB_cmd_atk_esconde takes unit u returns nothing
    if u!=null and LoadBoolean(DB_cmd_atk, 0, GetUnitTypeId(u)) and not LoadBoolean(DB_cmd_atk, 1, GetHandleId(u)) then
        call SaveBoolean(DB_cmd_atk, 1, GetHandleId(u), true)
        call BlzUnitHideAbility(u, 'Aatk', true)
    endif
endfunction

function DB_cmd_atk_filtro takes nothing returns boolean
    call DB_cmd_atk_esconde(GetFilterUnit())
    return false
endfunction

function DB_cmd_atk_boot takes nothing returns nothing
    local string lista="{{KK_CMD_ATAQUE_LISTA}}"
    local integer n=StringLength(lista)
    local integer i=0
    local integer id
    local region r
    local group g
    if DB_cmd_atk!=null then
        return
    endif
    set DB_cmd_atk=InitHashtable()
    loop
        exitwhen i+4>n
        set id=((DB_ord(SubString(lista, i, i+1))*256+DB_ord(SubString(lista, i+1, i+2)))*256+DB_ord(SubString(lista, i+2, i+3)))*256+DB_ord(SubString(lista, i+3, i+4))
        call SaveBoolean(DB_cmd_atk, 0, id, true)
        set i=i+5
    endloop
    set r=CreateRegion()
    call RegionAddRect(r, GetWorldBounds())
    call TriggerRegisterEnterRegion(CreateTrigger(), r, Filter(function DB_cmd_atk_filtro))
    set g=CreateGroup()
    call GroupEnumUnitsInRect(g, GetWorldBounds(), Filter(function DB_cmd_atk_filtro))
    call DestroyGroup(g)
    set r=null
    set g=null
endfunction
//{{KK_FIMSE:KK_CMD_ATAQUE}}
