function EXSetEffectSize takes effect e,real size returns nothing
    local integer i=DB_ef(e)
    if i>=0 then
        set DB_ef_size[i]=size
        if DB_ef_uni[i]!=null then
            call SetUnitScale(DB_ef_uni[i], size, size, size)
            return
        endif
        if DB_ef_car[i]!=null then
            if DB_ef_vis[i]!=null and not DB_ef_oculto[i] then
                call BlzSetSpecialEffectScale(DB_ef_vis[i], size)
            endif
            return
        endif
    endif
    if e!=null then
        call BlzSetSpecialEffectScale(e, size)
    endif
endfunction

function EXGetEffectSize takes effect e returns real
    local integer i=DB_ef_idx(e)
    if i>=0 then
        return DB_ef_size[i]
    endif
    if e==null then
        return 1.0
    endif
    return BlzGetSpecialEffectScale(e)
endfunction

function EXSetEffectSpeed takes effect e,real speed returns nothing
    local integer i=DB_ef_idx(e)
    if e==null then
        return
    endif
    if i>=0 then
        set DB_ef_vel[i]=speed
        if DB_ef_car[i]!=null then
            if DB_ef_vis[i]!=null then
                call BlzSetSpecialEffectTimeScale(DB_ef_vis[i], speed)
            endif
            return
        endif
    endif
    call BlzSetSpecialEffectTimeScale(e, speed)
endfunction

function EXSetEffectXY takes effect e,real x,real y returns nothing
    local integer i
    if e==null then
        return
    endif
    set i=DB_ef(e)
    if i<0 then
        call BlzSetSpecialEffectPosition(e, x, y, BlzGetLocalSpecialEffectZ(e))
        return
    endif
    set DB_ef_x[i]=x
    set DB_ef_y[i]=y
    set DB_ef_segue[i]=null
    if DB_ef_uni[i]!=null then
        call KK_leque_poe(DB_ef_uni[i], x, y)
        return
    endif
    if DB_ef_car[i]!=null then
        call KK_leque_poe(DB_ef_car[i], x, y)
        call DB_car_altura(i)
        return
    endif
    call BlzSetSpecialEffectPosition(e, DB_ef_x[i], DB_ef_y[i], DB_ef_z[i])
endfunction

function EXSetEffectZ takes effect e,real z returns nothing
    local integer i
    if e==null then
        return
    endif
    set i=DB_ef(e)
    if i<0 then
        call BlzSetSpecialEffectZ(e, z)
        return
    endif
    set DB_ef_z[i]=z
    if DB_ef_segue[i]!=null then
        set DB_ef_x[i]=GetWidgetX(DB_ef_segue[i])
        set DB_ef_y[i]=GetWidgetY(DB_ef_segue[i])
        set DB_ef_segue[i]=null
    endif
    if DB_ef_uni[i]!=null then
        return
    endif
    if DB_ef_car[i]!=null then
        call DB_car_altura(i)
        return
    endif
    call BlzSetSpecialEffectPosition(e, DB_ef_x[i], DB_ef_y[i], DB_ef_z[i])
endfunction

function EXGetEffectX takes effect e returns real
    local integer i=DB_ef_idx(e)
    if i<0 then
        if e==null then
            return 0.0
        endif
        return BlzGetLocalSpecialEffectX(e)
    endif
    if DB_ef_segue[i]!=null then
        return GetWidgetX(DB_ef_segue[i])
    endif
    return DB_ef_x[i]
endfunction

function EXGetEffectY takes effect e returns real
    local integer i=DB_ef_idx(e)
    if i<0 then
        if e==null then
            return 0.0
        endif
        return BlzGetLocalSpecialEffectY(e)
    endif
    if DB_ef_segue[i]!=null then
        return GetWidgetY(DB_ef_segue[i])
    endif
    return DB_ef_y[i]
endfunction

function EXGetEffectZ takes effect e returns real
    local integer i=DB_ef_idx(e)
    if i<0 then
        if e==null then
            return 0.0
        endif
        return BlzGetLocalSpecialEffectZ(e)
    endif
    return DB_ef_z[i]
endfunction

function EXEffectMatRotateX takes effect e,real deg returns nothing
    local integer i=DB_ef(e)
    if i<0 then
        return
    endif
    set DB_ef_rx[i]=DB_ef_rx[i]+deg*3.14159265/180.0
    set DB_ef_pend[i]=false
    if DB_ef_uni[i]!=null then
        return
    endif
    if DB_ef_car[i]!=null then
        call BlzSetSpecialEffectOrientation(DB_ef_vis[i], 0.0, 0.0, DB_ef_rx[i])
        return
    endif
    call BlzSetSpecialEffectOrientation(e, DB_ef_rz[i], DB_ef_ry[i], DB_ef_rx[i])
endfunction

function EXEffectMatRotateY takes effect e,real deg returns nothing
    local integer i=DB_ef(e)
    if i<0 then
        return
    endif
    set DB_ef_ry[i]=DB_ef_ry[i]+deg*3.14159265/180.0
    set DB_ef_pend[i]=false
    if DB_ef_uni[i]!=null then
        return
    endif
    if DB_ef_car[i]!=null then
        call DB_car_passo(i)
        return
    endif
    call BlzSetSpecialEffectOrientation(e, DB_ef_rz[i], DB_ef_ry[i], DB_ef_rx[i])
endfunction

function EXEffectMatRotateZ takes effect e,real deg returns nothing
    local integer i=DB_ef(e)
    if i<0 then
        return
    endif
    set DB_ef_rz[i]=DB_ef_rz[i]+deg*3.14159265/180.0
    set DB_ef_pend[i]=false
    if DB_ef_uni[i]!=null then
        call BlzSetUnitFacingEx(DB_ef_uni[i], DB_ef_rz[i]*180.0/3.14159265)
        return
    endif
    if DB_ef_car[i]==null and DB_CAR_LIGADO and DB_ef_sinc[i] and not DB_ef_solto[i] then
        call DB_ef_porta(i, e)
    endif
    if DB_ef_car[i]!=null then
        call BlzSetUnitFacingEx(DB_ef_car[i], DB_ef_rz[i]*180.0/3.14159265)
        return
    endif
    call BlzSetSpecialEffectOrientation(e, DB_ef_rz[i], DB_ef_ry[i], DB_ef_rx[i])
endfunction

function EXEffectMatScale takes effect e,real x,real y,real z returns nothing
    local integer i
    if e==null then
        return
    endif
    set i=DB_ef_idx(e)
    if i>=0 then
        set DB_ef_msc[i]=true
        set DB_ef_mx[i]=x
        set DB_ef_my[i]=y
        set DB_ef_mz[i]=z
        if DB_ef_uni[i]!=null then
            return
        endif
        if DB_ef_car[i]!=null then
            if DB_ef_vis[i]!=null and not DB_ef_oculto[i] then
                call BlzSetSpecialEffectMatrixScale(DB_ef_vis[i], x, y, z)
            endif
            return
        endif
    endif
    call BlzSetSpecialEffectMatrixScale(e, x, y, z)
endfunction

function DB_efp_aplica takes nothing returns nothing
    local integer k=0
    local integer i
    local effect e
    loop
        exitwhen k>=DB_efp_n
        set e=DB_efp_e[k]
        set i=DB_efp_i[k]
        if e!=null and DB_ef_pend[i] and DB_ef_vivo[i] and DB_ef_id[i]==GetHandleId(e) then
            set DB_ef_pend[i]=false
            if DB_ef_car[i]!=null then
                call BlzSetUnitFacingEx(DB_ef_car[i], DB_ef_rz[i]*180.0/3.14159265)
                call DB_car_passo(i)
            else
                call BlzSetSpecialEffectOrientation(e, DB_ef_rz[i], DB_ef_ry[i], DB_ef_rx[i])
            endif
        endif
        set DB_efp_e[k]=null
        set k=k+1
    endloop
    set DB_efp_n=0
    set e=null
endfunction

function EXEffectMatReset takes effect e returns nothing
    local integer i=DB_ef_idx(e)
    if i>=0 then
        set DB_ef_rx[i]=0.0
        set DB_ef_ry[i]=0.0
        set DB_ef_rz[i]=0.0
        if DB_ef_uni[i]!=null then
            return
        endif
        if DB_ef_car[i]!=null then
            if DB_ef_msc[i] and DB_ef_vis[i]!=null then
                call BlzResetSpecialEffectMatrix(DB_ef_vis[i])
            endif
            set DB_ef_msc[i]=false
            set DB_ef_mx[i]=1.0
            set DB_ef_my[i]=1.0
            set DB_ef_mz[i]=1.0
        endif
    endif
    if e==null then
        return
    endif
    if i>=0 and (DB_ef_car[i]!=null or not DB_ef_msc[i]) and DB_efp_n<DB_EFP_MAX then
        if not DB_ef_pend[i] then
            set DB_ef_pend[i]=true
            set DB_efp_e[DB_efp_n]=e
            set DB_efp_i[DB_efp_n]=i
            set DB_efp_n=DB_efp_n+1
            if DB_efp_n==1 then
                if DB_efp_tmr==null then
                    set DB_efp_tmr=CreateTimer()
                endif
                call TimerStart(DB_efp_tmr, 0.0, false, function DB_efp_aplica)
            endif
        endif
        return
    endif
    if i>=0 then
        set DB_ef_msc[i]=false
        set DB_ef_pend[i]=false
        set DB_ef_mx[i]=1.0
        set DB_ef_my[i]=1.0
        set DB_ef_mz[i]=1.0
        if DB_ef_car[i]!=null then
            call BlzSetUnitFacingEx(DB_ef_car[i], 0.0)
            call DB_car_passo(i)
            return
        endif
    endif
    call BlzResetSpecialEffectMatrix(e)
    call BlzSetSpecialEffectOrientation(e, 0.0, 0.0, 0.0)
endfunction

function DB_ef_uni_cor takes integer i returns nothing
    local integer r=255
    local integer g=255
    local integer b=255
    local integer a=255
    if DB_ef_cor[i]>=0 then
        set r=DB_ef_cor[i]/65536
        set g=ModuloInteger(DB_ef_cor[i]/256, 256)
        set b=ModuloInteger(DB_ef_cor[i], 256)
    endif
    if DB_ef_oculto[i] then
        set a=0
    endif
    call SetUnitVertexColor(DB_ef_uni[i], r, g, b, a)
endfunction

function DzSetEffectVisible takes effect whichEffect,boolean enable returns nothing
    local integer i
    if whichEffect==null then
        return
    endif
    set i=DB_ef(whichEffect)
    if i>=0 then
        set DB_ef_oculto[i]=not enable
    endif
    if i>=0 and DB_ef_uni[i]!=null then
        call DB_ef_uni_cor(i)
        return
    endif
    if i>=0 and DB_ef_car[i]!=null then
        if DB_ef_vis[i]!=null then
            if enable then
                call BlzSetSpecialEffectAlpha(DB_ef_vis[i], DB_ef_alfa[i])
                call BlzSetSpecialEffectScale(DB_ef_vis[i], DB_ef_size[i])
                if DB_ef_msc[i] and not DB_ef_assado[i] then
                    call BlzSetSpecialEffectMatrixScale(DB_ef_vis[i], DB_ef_mx[i], DB_ef_my[i], DB_ef_mz[i])
                endif
            else
                call BlzSetSpecialEffectAlpha(DB_ef_vis[i], 0)
                call BlzSetSpecialEffectScale(DB_ef_vis[i], 0.0)
            endif
        endif
        return
    endif
    if enable then
        call BlzSetSpecialEffectAlpha(whichEffect, 255)
        if i>=0 then
            call BlzSetSpecialEffectScale(whichEffect, DB_ef_size[i])
        else
            call BlzSetSpecialEffectScale(whichEffect, 1.0)
        endif
        call BlzResetSpecialEffectMatrix(whichEffect)
    else
        call BlzSetSpecialEffectAlpha(whichEffect, 0)
        call BlzSetSpecialEffectScale(whichEffect, 0.0)
        call BlzSetSpecialEffectMatrixScale(whichEffect, 0.0, 0.0, 0.0)
    endif
endfunction

function DzSetEffectVertexColor takes effect whichEffect,integer color returns nothing
    local integer c=color
    local integer i
    local integer r
    local integer g
    local integer b
    if whichEffect==null then
        return
    endif
    if c<0 then
        set c=c+0x7FFFFFFF+1
    endif
    set r=ModuloInteger(c/65536, 256)
    set g=ModuloInteger(c/256, 256)
    set b=ModuloInteger(c, 256)
    set i=DB_ef_idx(whichEffect)
    if i>=0 then
        set DB_ef_cor[i]=r*65536+g*256+b
        if DB_ef_uni[i]!=null then
            call DB_ef_uni_cor(i)
            return
        endif
        if DB_ef_car[i]!=null then
            if DB_ef_vis[i]!=null then
                call BlzSetSpecialEffectColor(DB_ef_vis[i], r, g, b)
            endif
            return
        endif
    endif
    call BlzSetSpecialEffectColor(whichEffect, r, g, b)
endfunction

function DzSetEffectVertexAlpha takes effect whichEffect,integer alpha returns nothing
    local integer i=DB_ef_idx(whichEffect)
    local effect c
    if whichEffect==null then
        return
    endif
    if DB_ef_ht!=null then
        set c=LoadEffectHandle(DB_ef_ht,GetHandleId(whichEffect),3)
        if c!=null then
            if i>=0 then
                set DB_ef_alfa[i]=alpha
            endif
            call BlzSetSpecialEffectAlpha(c, alpha)
            set c=null
            return
        endif
    endif
    if i>=0 then
        set DB_ef_alfa[i]=alpha
        if DB_ef_car[i]!=null then
            if DB_ef_vis[i]!=null and not DB_ef_oculto[i] then
                call BlzSetSpecialEffectAlpha(DB_ef_vis[i], alpha)
            endif
            return
        endif
    endif
    call BlzSetSpecialEffectAlpha(whichEffect, alpha)
endfunction

function DzSetEffectPos takes effect whichEffect,real x,real y,real z returns nothing
    local integer i
    if whichEffect==null then
        return
    endif
    call DB_efeito_anota(whichEffect, x, y, z)
    set i=DB_ef_idx(whichEffect)
    if i>=0 and DB_ef_uni[i]!=null then
        call KK_leque_poe(DB_ef_uni[i], x, y)
        return
    endif
    if i>=0 and DB_ef_car[i]!=null then
        call KK_leque_poe(DB_ef_car[i], x, y)
        call DB_car_altura(i)
        return
    endif
    call BlzSetSpecialEffectPosition(whichEffect, x, y, z)
endfunction

function DzSetEffectModel takes effect whichEffect,string model returns nothing
    if DB_ef_ht!=null and whichEffect!=null then
        call SaveStr(DB_ef_ht, GetHandleId(whichEffect), 2, model)
    endif
endfunction

function DB_seq_chave takes string m returns integer
    local string s=StringCase(m, false)
    local integer n=StringLength(s)
    if n>4 then
        if SubString(s, n-4, n)==".mdx" or SubString(s, n-4, n)==".mdl" then
            set s=SubString(s, 0, n-4)
        endif
    endif
    return StringHash(s)
endfunction

function DB_seq_tipo takes string m,integer index returns integer
    local integer t=0
    if m!=null and m!="" then
        if DB_seq_ht==null then
            call DB_seq_init()
        endif
        set t=LoadInteger(DB_seq_ht, DB_seq_chave(m), index)
    endif
    if t==0 then
        if index==1 then
            set t=2
        elseif index==2 then
            set t=1
        elseif index==3 then
            set t=7
        elseif index==4 then
            set t=6
        else
            set t=5
        endif
    endif
    return t
endfunction

function DzSetEffectAnimation takes effect whichEffect,integer index,integer flag returns nothing
    local string m=null
    local integer t=0
    local integer i
    if whichEffect==null then
        return
    endif
    set i=DB_ef_idx(whichEffect)
    if i>=0 then
        set DB_ef_anim[i]=index
        if DB_ef_car[i]!=null then
            if DB_ef_vis[i]!=null and DB_ef_ht!=null then
                call BlzPlaySpecialEffect(DB_ef_vis[i], ConvertAnimType(DB_seq_tipo(LoadStr(DB_ef_ht, GetHandleId(whichEffect), 1), index)-1))
            endif
            return
        endif
    endif
    if DB_ef_ht!=null then
        set m=LoadStr(DB_ef_ht, GetHandleId(whichEffect), 1)
    endif
    if m!=null and m!="" then
        if DB_seq_ht==null then
            call DB_seq_init()
        endif
        set t=LoadInteger(DB_seq_ht, DB_seq_chave(m), index)
    endif
    if t==0 then
        if index==1 then
            set t=2
        elseif index==2 then
            set t=1
        elseif index==3 then
            set t=7
        elseif index==4 then
            set t=6
        else
            set t=5
        endif
    endif
    call BlzPlaySpecialEffect(whichEffect, ConvertAnimType(t-1))
endfunction

function DzPlayEffectAnimation takes effect whichEffect,string anim,string link returns nothing
    local integer i=DB_ef_idx(whichEffect)
    if whichEffect==null or anim==null then
        return
    endif
    if i>=0 and DB_ef_car[i]!=null then
        if DB_ef_vis[i]!=null then
            call BlzSetSpecialEffectAnimation(DB_ef_vis[i], anim)
        endif
        return
    endif
    call BlzSetSpecialEffectAnimation(whichEffect, anim)
endfunction

//{{KK_SE:KK_UI_ANCORA}}
constant integer DB_ANCORA_BASE=0x7E000000
originframetype array DB_ancora_tipo
integer array DB_ancora_ix
boolean array DB_ancora_ok
integer DB_ancora_n=0
integer DB_ancora_tentativas=0
timer DB_ancora_timer=null
integer array DB_ancora_fila_f
integer array DB_ancora_fila_p
integer array DB_ancora_fila_r
integer array DB_ancora_fila_rp
real array DB_ancora_fila_x
real array DB_ancora_fila_y
integer DB_ancora_fila_n=0

function DB_ancora_tique takes nothing returns nothing
    local integer i=0
    local integer k=0
    local integer pend=0
    local framehandle f
    set DB_ancora_tentativas=DB_ancora_tentativas+1
    loop
        exitwhen i>=DB_ancora_n
        if not DB_ancora_ok[i] then
            set f=BlzGetOriginFrame(DB_ancora_tipo[i], DB_ancora_ix[i])
            if f!=null then
                if DB_frame_ht==null then
                    set DB_frame_ht=InitHashtable()
                endif
                call SaveFrameHandle(DB_frame_ht, DB_ANCORA_BASE+i, 0, f)
                set DB_ancora_ok[i]=true
            else
                set pend=pend+1
            endif
        endif
        set i=i+1
    endloop
    set i=0
    loop
        exitwhen i>=DB_ancora_fila_n
        if DB_ancora_ok[DB_ancora_fila_r[i]-DB_ANCORA_BASE] or DB_ancora_tentativas>=80 then
            set f=DB_fh(DB_ancora_fila_f[i])
            if f!=null and DB_fh(DB_ancora_fila_r[i])!=null then
                call BlzFrameSetPoint(f, DB_p(DB_ancora_fila_p[i]), DB_fh(DB_ancora_fila_r[i]), DB_p(DB_ancora_fila_rp[i]), DB_ancora_fila_x[i], DB_ancora_fila_y[i])
            elseif f!=null then
                call BlzFrameSetAbsPoint(f, DB_p(DB_ancora_fila_p[i]), DB_ancora_fila_x[i], DB_ancora_fila_y[i])
            endif
        else
            set DB_ancora_fila_f[k]=DB_ancora_fila_f[i]
            set DB_ancora_fila_p[k]=DB_ancora_fila_p[i]
            set DB_ancora_fila_r[k]=DB_ancora_fila_r[i]
            set DB_ancora_fila_rp[k]=DB_ancora_fila_rp[i]
            set DB_ancora_fila_x[k]=DB_ancora_fila_x[i]
            set DB_ancora_fila_y[k]=DB_ancora_fila_y[i]
            set k=k+1
        endif
        set i=i+1
    endloop
    set DB_ancora_fila_n=k
    if (pend==0 and k==0) or DB_ancora_tentativas>=80 then
        call PauseTimer(DB_ancora_timer)
    endif
    set f=null
endfunction

function DB_ancora_reserva takes originframetype tipo,integer index,integer chave returns integer
    local integer id
    if DB_ancora_n>=256 then
        return 0
    endif
    set id=DB_ANCORA_BASE+DB_ancora_n
    set DB_ancora_tipo[DB_ancora_n]=tipo
    set DB_ancora_ix[DB_ancora_n]=index
    set DB_ancora_ok[DB_ancora_n]=false
    set DB_ancora_n=DB_ancora_n+1
    if DB_origem_n<DB_MAX then
        set DB_origem[DB_origem_n]=id
        set DB_origem_chave[DB_origem_n]=chave
        set DB_origem_n=DB_origem_n+1
    endif
    if DB_ancora_timer==null then
        set DB_ancora_timer=CreateTimer()
    endif
    set DB_ancora_tentativas=0
    call TimerStart(DB_ancora_timer, 0.25, true, function DB_ancora_tique)
    return id
endfunction
//{{KK_FIMSE:KK_UI_ANCORA}}

function DB_origin takes originframetype tipo,integer index returns integer
    local integer i=0
    local integer chave
    local framehandle f
    set chave=GetHandleId(tipo)*64+index
    loop
        exitwhen i>=DB_origem_n
        if DB_origem_chave[i]==chave then
            return DB_origem[i]
        endif
        set i=i+1
    endloop
    set f=BlzGetOriginFrame(tipo, index)
    if f==null then
        //{{KK_SE:KK_UI_ANCORA}}
        return DB_ancora_reserva(tipo, index, chave)
        //{{KK_FIMSE:KK_UI_ANCORA}}
        return 0
    endif
    set i=DB_fid(f)
    if i==0 then
        return 0
    endif
    if DB_origem_n<DB_MAX then
        set DB_origem[DB_origem_n]=i
        set DB_origem_chave[DB_origem_n]=chave
        set DB_origem_n=DB_origem_n+1
    endif
    if index==0 then
        if tipo==ORIGIN_FRAME_UBERTOOLTIP then
            set DB_dica_id=i
        elseif tipo==ORIGIN_FRAME_TOOLTIP then
            set DB_dica_id2=i
        endif
    endif
    return i
endfunction

//{{KK_SE:KK_UI_MSG}}
integer array DB_msg_id
integer DB_msg_n=0
hashtable DB_msg_ht=InitHashtable()

function DB_msg_marca takes integer id returns integer
    local integer i=0
    if id==0 then
        return 0
    endif
    loop
        exitwhen i>=DB_msg_n
        if DB_msg_id[i]==id then
            return id
        endif
        set i=i+1
    endloop
    if DB_msg_n<8 then
        set DB_msg_id[DB_msg_n]=id
        set DB_msg_n=DB_msg_n+1
        call SaveBoolean(DB_msg_ht, id, 0, true)
    endif
    return id
endfunction

function DB_eh_msg takes integer id returns boolean
    return id!=0 and LoadBoolean(DB_msg_ht, id, 0)
endfunction

framehandle DB_msg_console=null
boolean DB_msg_console_escondido=false

function DB_msg_lk takes nothing returns real
    local integer w=BlzGetLocalClientWidth()
    local integer h=BlzGetLocalClientHeight()
    local real prop
    if w<=0 or h<=0 then
        return 1.0
    endif
    set prop=I2R(w)/I2R(h)
    if prop>2.4 then
        set prop=2.4
    endif
    if prop>4.0/3.0 then
        return prop*0.6/0.8
    endif
    return 1.0
endfunction

function DB_msg_lx takes real x returns real
    local integer w=BlzGetLocalClientWidth()
    local integer h=BlzGetLocalClientHeight()
    local real prop
    if w<=0 or h<=0 then
        return x
    endif
    set prop=I2R(w)/I2R(h)
    if prop>2.4 then
        set prop=2.4
    endif
    if prop<=4.0/3.0 then
        return x
    endif
    return x*(prop*0.6/0.8)-(prop*0.6-0.8)/2.0
endfunction

function DB_msg_console_esconde takes nothing returns nothing
    local framehandle ui=DB_msg_console
    local framehandle barra=null
    local framehandle cmd=null
    local framehandle inv=null
    local framehandle capa=null
    local framehandle tip=null
    local framehandle tip2=null
    local framehandle rec=null
    local framehandle menu=null
    local framehandle dz=null
    if DB_msg_console_escondido then
        return
    endif
    if ui==null then
        set ui=BlzGetFrameByName("ConsoleUI", 0)
    endif
    if ui==null then
        return
    endif
    set DB_msg_console_escondido=true
    call BlzEnableUIAutoPosition(false)
    if BlzFrameGetChildrenCount(ui)>5 then
        set dz=BlzFrameGetChild(ui, 5)
        if dz!=null and BlzFrameGetChildrenCount(dz)==0 and BlzFrameGetWidth(dz)>0.15 and BlzFrameGetWidth(dz)<0.2 then
            call BlzFrameSetVisible(dz, false)
            call BlzFrameClearAllPoints(dz)
            call BlzFrameSetSize(dz, 0.0001, 0.0001)
            call BlzFrameSetAbsPoint(dz, FRAMEPOINT_TOPRIGHT, -0.5, -0.5)
        endif
        set dz=null
    endif
    set cmd=BlzGetFrameByName("CommandBarFrame", 0)
    if cmd!=null then
        call BlzFrameSetParent(cmd, ui)
    endif
    set inv=BlzGetFrameByName("SimpleInventoryBar", 0)
    if inv!=null then
        call BlzFrameSetParent(inv, ui)
        call BlzFrameSetVisible(inv, true)
    endif
    set tip=BlzGetOriginFrame(ORIGIN_FRAME_UBERTOOLTIP, 0)
    if tip!=null then
        call BlzFrameSetParent(tip, ui)
    endif
    set tip2=BlzGetOriginFrame(ORIGIN_FRAME_TOOLTIP, 0)
    if tip2!=null then
        call BlzFrameSetParent(tip2, ui)
    endif
    set barra=BlzGetFrameByName("ConsoleBottomBar", 0)
    if barra!=null then
        call BlzFrameSetVisible(barra, false)
    endif
    set rec=BlzGetFrameByName("ResourceBarFrame", 0)
    if rec!=null then
        call BlzFrameSetVisible(rec, true)
    endif
    set menu=BlzGetFrameByName("UpperButtonBarFrame", 0)
    if menu!=null then
        call BlzFrameSetVisible(menu, true)
    endif
    set capa=BlzGetFrameByName("SimpleInventoryCover", 0)
    if capa!=null then
        call BlzFrameClearAllPoints(capa)
        call BlzFrameSetAbsPoint(capa, FRAMEPOINT_BOTTOMLEFT, 0.0, -6.0)
        call BlzFrameSetAbsPoint(capa, FRAMEPOINT_BOTTOMRIGHT, 0.1, -6.0)
    endif
    set ui=null
    set barra=null
    set cmd=null
    set inv=null
    set capa=null
    set tip=null
    set tip2=null
    set rec=null
    set menu=null
endfunction

//{{KK_FIMSE:KK_UI_MSG}}
function DzGetGameUI takes nothing returns integer
    return DB_origin(ORIGIN_FRAME_GAME_UI, 0)
endfunction

function DzFrameGetPortrait takes nothing returns integer
    //{{KK_SE:KK_UI_FORA}}
    if DB_ui_ht!=null then
        call SaveInteger(DB_ui_ht, DB_origin(ORIGIN_FRAME_PORTRAIT, 0), DB_FORA_TIPO, 1)
    endif
    //{{KK_FIMSE:KK_UI_FORA}}
    return DB_origin(ORIGIN_FRAME_PORTRAIT, 0)
endfunction

function DzFrameGetLowerLevelFrame takes nothing returns integer
    local framehandle f=BlzGetFrameByName("ConsoleUIBackdrop", 0)
    if f==null then
        return DzGetGameUI()
    endif
    return DB_fid(f)
endfunction

function DzFrameGetTooltip takes nothing returns integer
    return DB_origin(ORIGIN_FRAME_TOOLTIP, 0)
endfunction

boolean DB_ui_escondida=false

//{{KK_SE:KK_UI_PAI}}
integer array DB_pai_id
framehandle array DB_pai_fh
integer DB_pai_n=0
hashtable DB_pai_ht=InitHashtable()

function DB_pai_marca takes integer id returns integer
    local integer i=0
    local integer k
    local framehandle f
    if id==0 then
        return 0
    endif
    if LoadInteger(DB_pai_ht, id, 0)>0 then
        return id
    endif
    set f=DB_fh(id)
    if f!=null and DB_pai_n<48 then
        set DB_pai_id[DB_pai_n]=id
        call SaveInteger(DB_pai_ht, id, 0, DB_pai_n+1)
        set k=0
        loop
            set f=BlzFrameGetParent(f)
            exitwhen f==null or k>=3 or f==BlzGetOriginFrame(ORIGIN_FRAME_GAME_UI, 0) or f==BlzGetFrameByName("ConsoleUI", 0)
            set DB_pai_fh[DB_pai_n*3+k]=f
            set k=k+1
        endloop
        set DB_pai_n=DB_pai_n+1
    endif
    set f=null
    return id
endfunction

framehandle array DB_pai_det
integer DB_pai_det_n=-1
timer DB_pai_det_t=null
boolean DB_pai_det_on=false

function DB_pai_det_esconde takes nothing returns nothing
    local integer i=0
    if DB_pai_det_n<0 then
        set DB_pai_det[0]=BlzGetFrameByName("SimpleInfoPanelUnitDetail", 0)
        set DB_pai_det[1]=BlzGetFrameByName("SimpleInfoPanelBuildingDetail", 0)
        set DB_pai_det[2]=BlzGetFrameByName("SimpleInfoPanelItemDetail", 0)
        set DB_pai_det[3]=BlzGetFrameByName("SimpleInfoPanelDestructableDetail", 0)
        set DB_pai_det[4]=BlzGetFrameByName("SimpleInfoPanelCargoDetail", 0)
        set DB_pai_det_n=5
    endif
    loop
        exitwhen i>=DB_pai_det_n
        if DB_pai_det[i]!=null and BlzFrameIsVisible(DB_pai_det[i]) then
            call BlzFrameSetVisible(DB_pai_det[i], false)
        endif
        set i=i+1
    endloop
endfunction

function DB_pai_mostra takes integer id returns nothing
    local integer i
    local integer k=0
    if id==0 then
        return
    endif
    set i=LoadInteger(DB_pai_ht, id, 0)-1
    if i<0 then
        return
    endif
    loop
        exitwhen k>=3 or DB_pai_fh[i*3+k]==null
        call BlzFrameSetVisible(DB_pai_fh[i*3+k], true)
        set k=k+1
    endloop
    if k>1 and DB_ui_escondida then
        set k=0
        loop
            exitwhen k>=3 or DB_pai_fh[i*3+k]==null
            call BlzFrameSetSize(DB_pai_fh[i*3+k], 0.0001, 0.0001)
            set k=k+1
        endloop
        if not DB_pai_det_on then
            set DB_pai_det_on=true
            call DB_pai_det_esconde()
            if DB_pai_det_t==null then
                set DB_pai_det_t=CreateTimer()
            endif
            call TimerStart(DB_pai_det_t, 0.03, true, function DB_pai_det_esconde)
        endif
    endif
endfunction

function DB_item_nome takes integer index returns integer
    local integer i=0
    local integer chave=-1000-index
    local framehandle f
    loop
        exitwhen i>=DB_origem_n
        if DB_origem_chave[i]==chave then
            return DB_origem[i]
        endif
        set i=i+1
    endloop
    set f=BlzGetFrameByName("InventoryButton_"+I2S(index), 0)
    if f==null then
        return DB_origin(ORIGIN_FRAME_ITEM_BUTTON, index)
    endif
    set i=DB_fid(f)
    set f=null
    if i!=0 and DB_origem_n<DB_MAX then
        set DB_origem[DB_origem_n]=i
        set DB_origem_chave[DB_origem_n]=chave
        set DB_origem_n=DB_origem_n+1
    endif
    return i
endfunction

//{{KK_FIMSE:KK_UI_PAI}}
function DB_comando_nome takes integer index returns integer
    local integer i=0
    local integer chave=-2000-index
    local framehandle f
    loop
        exitwhen i>=DB_origem_n
        if DB_origem_chave[i]==chave then
            return DB_origem[i]
        endif
        set i=i+1
    endloop
    set f=BlzGetFrameByName("CommandButton_"+I2S(index), 0)
    if f==null then
        return DB_origin(ORIGIN_FRAME_COMMAND_BUTTON, index)
    endif
    set i=DB_fid(f)
    set f=null
    if i!=0 and DB_origem_n<DB_MAX then
        set DB_origem[DB_origem_n]=i
        set DB_origem_chave[DB_origem_n]=chave
        set DB_origem_n=DB_origem_n+1
    endif
    return i
endfunction

function DzFrameGetCommandBarButton takes integer row,integer column returns integer
    //{{KK_SE:KK_UI_COMANDO_ESCALA}}
    if DB_ui_ht!=null and row>=0 and row<3 and column>=0 and column<4 then
        call SaveInteger(DB_ui_ht, DB_comando_nome(row*4+column), DB_CMD_N, row*4+column+1)
    endif
    //{{KK_FIMSE:KK_UI_COMANDO_ESCALA}}
    return DB_comando_nome(row*4+column)
endfunction

function DzFrameGetHeroBarButton takes integer buttonId returns integer
    //{{KK_SE:KK_UI_FORA}}
    if DB_FORA_HEROI and buttonId==0 and DB_ui_ht!=null then
        call SaveInteger(DB_ui_ht, DB_origin(ORIGIN_FRAME_HERO_BUTTON, 0), DB_FORA_TIPO, 2)
    endif
    //{{KK_FIMSE:KK_UI_FORA}}
    //{{KK_SE:KK_UI_PAI}}
    return DB_pai_marca(DB_origin(ORIGIN_FRAME_HERO_BUTTON, buttonId))
    //{{KK_FIMSE:KK_UI_PAI}}
    return DB_origin(ORIGIN_FRAME_HERO_BUTTON, buttonId)
endfunction

function DzFrameGetHeroManaBar takes integer buttonId returns integer
    return DB_origin(ORIGIN_FRAME_HERO_MANA_BAR, buttonId)
endfunction

function DzFrameGetItemBarButton takes integer buttonId returns integer
    //{{KK_SE:KK_UI_PAI}}
    return DB_pai_marca(DB_item_nome(buttonId))
    //{{KK_FIMSE:KK_UI_PAI}}
    return DB_origin(ORIGIN_FRAME_ITEM_BUTTON, buttonId)
endfunction

constant integer DB_UI_TEX=492
constant integer DB_UI_TEX_FLAG=493
constant integer DB_UI_TXT_SOMA=494
constant integer DB_UI_NOSSO=495
constant integer DB_UI_SD_PODE=520
//{{KK_SE:KK_UI_ESCONDE_UMA}}
constant integer DB_UI_VIS=496
//{{KK_FIMSE:KK_UI_ESCONDE_UMA}}

function DB_ui_nosso takes integer nid returns integer
    if DB_ui_ht!=null and nid!=0 then
        call SaveBoolean(DB_ui_ht, nid, DB_UI_NOSSO, true)
    endif
    return nid
endfunction
//{{KK_SE:KK_UI_IGUAL}}

constant integer DB_UI_IG_VIS=500
constant integer DB_UI_IG_PAI=501
constant integer DB_UI_IG_W=502
constant integer DB_UI_IG_H=503
constant integer DB_UI_IG_ESC=504
constant integer DB_UI_IG_COR=505
constant integer DB_UI_IG_VTX=506
constant integer DB_UI_IG_FNT=507
constant integer DB_UI_IG_ALI=510
constant integer DB_UI_IG_DICA=511

function DB_ui_ig_igual takes real a,real b returns boolean
    return a-b<0.000001 and b-a<0.000001
endfunction

function DB_ui_ig_mesmo_vis takes integer frame,framehandle f,boolean enable returns boolean
    local framehandle p
    local integer pai
    if not HaveSavedBoolean(DB_ui_ht, frame, DB_UI_IG_VIS) or LoadBoolean(DB_ui_ht, frame, DB_UI_IG_VIS)!=enable then
        return false
    endif
    if BlzFrameIsVisible(f) then
        return enable
    endif
    if not enable then
        return true
    endif
    set pai=LoadInteger(DB_ui_ht, frame, DB_UI_IG_PAI)
    if pai==0 then
        set pai=LoadInteger(DB_ui_ht, frame, DB_MUNDO_PAI)
    endif
    set p=DB_fh(pai)
    if p==null then
        return false
    endif
    return not BlzFrameIsVisible(p)
endfunction

function DB_ui_ig_mesma_fonte takes integer frame,string arq,real altura,integer flag returns boolean
    if DB_ui_ht==null or not LoadBoolean(DB_ui_ht, frame, DB_UI_NOSSO) then
        return false
    endif
    if arq==null then
        set arq=""
    endif
    if HaveSavedString(DB_ui_ht, frame, DB_UI_IG_FNT) and LoadStr(DB_ui_ht, frame, DB_UI_IG_FNT)==arq and DB_ui_ig_igual(LoadReal(DB_ui_ht, frame, DB_UI_IG_FNT+1), altura) and LoadInteger(DB_ui_ht, frame, DB_UI_IG_FNT+2)==flag then
        return true
    endif
    call SaveStr(DB_ui_ht, frame, DB_UI_IG_FNT, arq)
    call SaveReal(DB_ui_ht, frame, DB_UI_IG_FNT+1, altura)
    call SaveInteger(DB_ui_ht, frame, DB_UI_IG_FNT+2, flag)
    call RemoveSavedReal(DB_ui_ht, frame, DB_UI_IG_ESC)
    return false
endfunction
//{{KK_FIMSE:KK_UI_IGUAL}}

function DzFrameShow takes integer frame,boolean enable returns nothing
    local framehandle f=DB_fh(frame)
    if DB_simples_tipo(frame)!=0 then
        call DB_simples_mostra(frame, enable)
        return
    endif
    if f!=null then
        if DB_ui_ht!=null and HaveSavedHandle(DB_ui_ht, frame, DB_MUNDO_TT) then
            call SetTextTagVisibility(LoadTextTagHandle(DB_ui_ht, frame, DB_MUNDO_TT), enable)
            return
        endif
        //{{KK_SE:KK_UI_PAI}}
        if enable then
            call DB_pai_mostra(frame)
        endif
        //{{KK_FIMSE:KK_UI_PAI}}
        //{{KK_SE:KK_UI_IGUAL}}
        if DB_ui_ht!=null and LoadBoolean(DB_ui_ht, frame, DB_UI_NOSSO) and not LoadBoolean(DB_ui_ht, frame, DB_UI_IG_DICA) then
            if DB_ui_ig_mesmo_vis(frame, f, enable) then
                return
            endif
            call SaveBoolean(DB_ui_ht, frame, DB_UI_IG_VIS, enable)
        endif
        //{{KK_FIMSE:KK_UI_IGUAL}}
        if enable and BlzFrameIsVisible(f) then
            //{{KK_SE:KK_UI_ESCONDE_UMA}}
            if DB_ui_ht!=null and LoadBoolean(DB_ui_ht, frame, DB_UI_NOSSO) then
                call SaveBoolean(DB_ui_ht, frame, DB_UI_VIS, true)
            endif
            //{{KK_FIMSE:KK_UI_ESCONDE_UMA}}
            return
        endif
        //{{KK_SE:KK_UI_ESCONDE_UMA}}
        if DB_ui_ht!=null and LoadBoolean(DB_ui_ht, frame, DB_UI_NOSSO) then
            if not enable and HaveSavedBoolean(DB_ui_ht, frame, DB_UI_VIS) and not LoadBoolean(DB_ui_ht, frame, DB_UI_VIS) and not BlzFrameIsVisible(f) then
                return
            endif
            call SaveBoolean(DB_ui_ht, frame, DB_UI_VIS, enable)
        endif
        //{{KK_FIMSE:KK_UI_ESCONDE_UMA}}
        call BlzFrameSetVisible(f, enable)
    endif
endfunction

function DzFrameSetEnable takes integer name,boolean enable returns nothing
    local framehandle f=DB_fh(name)
    if DB_simples_tipo(name)!=0 then
        return
    endif
    if f!=null then
        //{{KK_SE:KK_UI_IGUAL}}
        if DB_ui_ht!=null and LoadBoolean(DB_ui_ht, name, DB_UI_NOSSO) and BlzFrameGetEnable(f)==enable then
            return
        endif
        //{{KK_FIMSE:KK_UI_IGUAL}}
        call BlzFrameSetEnable(f, enable)
    endif
endfunction

//{{KK_SE:KK_UI_ALFA}}
function DB_ui_alfa takes string s returns string
    local integer i=0
    local integer ult=0
    local integer n=StringLength(s)
    local string r=""
    local string c
    local boolean achou=false
    if s==null or n<4 then
        return s
    endif
    loop
        exitwhen i>n-4
        set c=SubString(s, i, i+4)
        if c=="|c00" or c=="|C00" then
            set r=r+SubString(s, ult, i)+"|cff"
            set i=i+4
            set ult=i
            set achou=true
        else
            set i=i+1
        endif
    endloop
    if not achou then
        return s
    endif
    return r+SubString(s, ult, n)
endfunction
//{{KK_FIMSE:KK_UI_ALFA}}

function DzFrameSetText takes integer frame,string text returns nothing
    local framehandle f=DB_fh(frame)
    local integer pai
    local string s
    if f!=null then
        //{{KK_SE:KK_UI_ALFA}}
        set text=DB_ui_alfa(text)
        //{{KK_FIMSE:KK_UI_ALFA}}
        if text==null then
            set s=""
        else
            set s=text
        endif
        if BlzFrameGetText(f)!=s or (DB_ui_ht!=null and LoadBoolean(DB_ui_ht, frame, DB_UI_TXT_SOMA)) then
            call BlzFrameSetText(f, s)
        endif
        if DB_ui_ht!=null then
            set pai=LoadInteger(DB_ui_ht, frame, DB_MUNDO_PAI)
            if pai!=0 and HaveSavedHandle(DB_ui_ht, pai, DB_MUNDO_TT) then
                call DB_mundo_texto(pai, text)
            endif
        endif
    endif
endfunction

function DzFrameAddText takes integer frame,string text returns nothing
    local framehandle f=DB_fh(frame)
    if f!=null then
        if DB_ui_ht!=null then
            call SaveBoolean(DB_ui_ht, frame, DB_UI_TXT_SOMA, true)
        endif
        if text==null then
            call BlzFrameAddText(f, "")
        else
            call BlzFrameAddText(f, text)
        endif
    endif
endfunction

//{{KK_SE:KK_UI_LARGA}}
boolean DB_larga_ok=false
real DB_larga_sx=1.0
real DB_larga_dx=0.0
leaderboard DB_larga_placar=null
framehandle DB_larga_raiz=null
boolean DB_larga_no_placar=false
integer DB_larga_tentativas=0
string DB_larga_pai_nome=""
boolean DB_fdf_fixo=false
real DB_fdf_mini_dx=0.0
boolean DB_mini_ok=false

function DB_larga_placar_quadro takes nothing returns framehandle
    local framehandle f=BlzGetFrameByName("Leaderboard", 0)
    if f==null or GetHandleId(f)==0 then
        return null
    endif
    call BlzFrameSetSize(f, 0.0, 0.0)
    call BlzFrameSetVisible(BlzGetFrameByName("LeaderboardBackdrop", 0), false)
    call BlzFrameSetVisible(BlzGetFrameByName("LeaderboardTitle", 0), false)
    return f
endfunction

function DB_larga_raiz_poe takes nothing returns boolean
    local framehandle f
    if DB_larga_raiz!=null then
        return true
    endif
    if DB_ui_escondida then
        set f=BlzGetFrameByName("ConsoleUIBackdrop", 0)
        if f==null then
            set f=DB_fundo_tela
        endif
        if f!=null then
            set DB_larga_raiz=BlzCreateFrameByType("FRAME", "DB_larga_raiz", f, "", 0)
            if DB_larga_raiz!=null then
                set DB_larga_no_placar=true
                set DB_larga_pai_nome="ConsoleUIBackdrop"
                return true
            endif
        endif
    endif
    if DB_larga_placar==null then
        return false
    endif
    if not DB_larga_no_placar then
        call LeaderboardDisplay(DB_larga_placar, true)
    endif
    set f=DB_larga_placar_quadro()
    if f!=null then
        set DB_larga_no_placar=true
        set DB_larga_pai_nome="Leaderboard"
    else
        set f=BlzGetFrameByName("ConsoleUIBackdrop", 0)
        set DB_larga_pai_nome="ConsoleUIBackdrop"
    endif
    if f==null then
        return false
    endif
    set DB_larga_raiz=BlzCreateFrameByType("FRAME", "DB_larga_raiz", f, "", 0)
    return DB_larga_raiz!=null
endfunction

//{{KK_FIMSE:KK_UI_LARGA}}
//{{KK_SE:KK_UI_LARGA_QUIETA}}
function DB_larga_vigia takes nothing returns nothing
    local framehandle f=BlzGetFrameByName("Leaderboard", 0)
    local framehandle b=BlzGetFrameByName("LeaderboardBackdrop", 0)
    local framehandle t=BlzGetFrameByName("LeaderboardTitle", 0)
    if not IsLeaderboardDisplayed(DB_larga_placar) then
        call LeaderboardDisplay(DB_larga_placar, true)
    endif
    if f!=null and GetHandleId(f)!=0 then
        if BlzFrameGetWidth(f)!=0.0 or BlzFrameGetHeight(f)!=0.0 then
            call BlzFrameSetSize(f, 0.0, 0.0)
        endif
        if BlzFrameIsVisible(b) then
            call BlzFrameSetVisible(b, false)
        endif
        if BlzFrameIsVisible(t) then
            call BlzFrameSetVisible(t, false)
        endif
    endif
    set f=null
    set b=null
    set t=null
endfunction

//{{KK_FIMSE:KK_UI_LARGA_QUIETA}}
//{{KK_SE:KK_UI_LARGA}}
function DB_larga_poe takes nothing returns nothing
    local framehandle f
    if not DB_mini_ok then
        call DB_larga_minimapa()
    endif
    //{{KK_FIMSE:KK_UI_LARGA}}
    //{{KK_SE:KK_UI_LARGA_QUIETA}}
    if DB_larga_raiz==null then
        call DB_larga_raiz_poe()
        return
    endif
    if DB_ui_escondida then
        return
    endif
    if DB_larga_no_placar then
        call DB_larga_vigia()
    else
        call LeaderboardDisplay(DB_larga_placar, true)
        set f=DB_larga_placar_quadro()
        if f!=null then
            call BlzFrameSetParent(DB_larga_raiz, f)
            set DB_larga_no_placar=true
            set DB_larga_pai_nome="Leaderboard"
        endif
        set f=null
    endif
    return
    //{{KK_FIMSE:KK_UI_LARGA_QUIETA}}
    //{{KK_SE:KK_UI_LARGA}}
    set DB_larga_tentativas=DB_larga_tentativas+1
    call LeaderboardDisplay(DB_larga_placar, true)
    set f=DB_larga_placar_quadro()
    if f!=null and not DB_larga_no_placar then
        call BlzFrameSetParent(DB_larga_raiz, f)
        set DB_larga_no_placar=true
    endif
    if DB_larga_tentativas>=40 then
        call DestroyTimer(GetExpiredTimer())
    endif
    set f=null
endfunction

function DB_larga_minimapa takes nothing returns nothing
    local framehandle f
    if not DB_fdf_fixo or DB_mini_ok or DB_larga_raiz==null then
        return
    endif
    call DB_larga_mede()
    if DB_larga_sx<=1.0 then
        return
    endif
    set f=BlzGetOriginFrame(ORIGIN_FRAME_MINIMAP, 0)
    if f==null then
        return
    endif
    call BlzFrameSetParent(f, DB_larga_raiz)
    call BlzFrameSetVisible(f, true)
    call BlzEnableUIAutoPosition(false)
    call BlzFrameClearAllPoints(f)
    call BlzFrameSetSize(f, 0.139375, 0.138125)
    call BlzFrameSetAbsPoint(f, FRAMEPOINT_BOTTOMLEFT, DB_lx(0.009)+DB_fdf_mini_dx, 0.007)
    call BlzFrameSetAbsPoint(f, FRAMEPOINT_TOPRIGHT, DB_lx(0.009)+DB_fdf_mini_dx+0.139375, 0.145125)
    set DB_mini_ok=true
    set f=null
endfunction

function DB_larga_boot takes nothing returns nothing
    local integer i=0
    local framehandle f
    set DB_larga_placar=CreateLeaderboard()
    call LeaderboardSetLabel(DB_larga_placar, "")
    loop
        exitwhen i>=bj_MAX_PLAYER_SLOTS
        call PlayerSetLeaderboard(Player(i), DB_larga_placar)
        set i=i+1
    endloop
    call LeaderboardDisplay(DB_larga_placar, true)
    if DB_larga_placar_quadro()!=null then
        set DB_larga_no_placar=true
    endif
    call TimerStart(CreateTimer(), 0.5, true, function DB_larga_poe)
    call DB_larga_minimapa()
    set f=null
endfunction

function DB_larga_mede takes nothing returns nothing
    local integer w
    local integer h
    local real prop
    if DB_fdf_fixo then
        set DB_larga_ok=true
        set DB_larga_sx=4.0/3.0
        set DB_larga_dx=0.4/3.0
        return
    endif
    if DB_larga_ok then
        return
    endif
    set w=BlzGetLocalClientWidth()
    set h=BlzGetLocalClientHeight()
    if w<=0 or h<=0 then
        set prop=16.0/9.0
        set DB_larga_ok=true
    else
        set prop=I2R(w)/I2R(h)
        set DB_larga_ok=true
    endif
    if prop<=4.0/3.0 then
        set prop=16.0/9.0
    endif
    if prop>2.4 then
        set prop=2.4
    endif
    if prop>4.0/3.0 then
        set DB_larga_sx=prop*0.6/0.8
        set DB_larga_dx=(prop*0.6-0.8)/2.0
    endif
endfunction

function DB_lx takes real x returns real
    call DB_larga_mede()
    return x*DB_larga_sx-DB_larga_dx
endfunction

function DB_larga_k takes nothing returns real
    call DB_larga_mede()
    return DB_larga_sx
endfunction

boolean DB_larga_estreito=false
constant integer DB_LARGA_ESTREITO=490

function KK_larga_estreito takes boolean b returns nothing
    set DB_larga_estreito=b
endfunction

function DB_larga_4x3 takes integer frame returns boolean
    if frame==0 then
        return DB_larga_estreito
    endif
    if DB_larga_estreito then
        call SaveBoolean(DB_ui_ht, frame, DB_LARGA_ESTREITO, true)
        return true
    endif
    return LoadBoolean(DB_ui_ht, frame, DB_LARGA_ESTREITO)
endfunction

real DB_larga_fator=1.0
constant integer DB_LARGA_FATOR=491

function KK_larga_fator takes real f returns nothing
    set DB_larga_fator=f
endfunction

function DB_larga_f takes integer frame returns real
    if frame==0 then
        return 1.0
    endif
    if DB_larga_fator!=1.0 then
        call SaveReal(DB_ui_ht, frame, DB_LARGA_FATOR, DB_larga_fator)
        return DB_larga_fator
    endif
    if HaveSavedReal(DB_ui_ht, frame, DB_LARGA_FATOR) then
        return LoadReal(DB_ui_ht, frame, DB_LARGA_FATOR)
    endif
    return 1.0
endfunction

function DB_larga_f_ref takes integer frame returns real
    if frame!=0 and HaveSavedReal(DB_ui_ht, frame, DB_LARGA_FATOR) then
        return LoadReal(DB_ui_ht, frame, DB_LARGA_FATOR)
    endif
    return 1.0
endfunction

function DB_larga_herda takes integer nid,integer parent returns nothing
    if nid==0 then
        return
    endif
    if DB_larga_fator!=1.0 then
        call SaveReal(DB_ui_ht, nid, DB_LARGA_FATOR, DB_larga_fator)
    elseif parent!=0 and HaveSavedReal(DB_ui_ht, parent, DB_LARGA_FATOR) then
        call SaveReal(DB_ui_ht, nid, DB_LARGA_FATOR, LoadReal(DB_ui_ht, parent, DB_LARGA_FATOR))
    endif
endfunction

function DB_larga_pai takes integer parent,framehandle p returns framehandle
    if parent!=0 and parent==DzGetGameUI() then
        if DB_larga_raiz!=null then
            return DB_larga_raiz
        endif
        if DB_larga_raiz_poe() then
            return DB_larga_raiz
        endif
        if DB_fundo_tela==null then
            set DB_fundo_tela=BlzGetFrameByName("ConsoleUIBackdrop", 0)
        endif
        if DB_fundo_tela!=null then
            return DB_fundo_tela
        endif
    endif
    return p
endfunction

integer DB_diag_n=0
integer DB_diag_side=0
integer DB_diag_gauge=0
real DB_diag_L=0.0
real DB_diag_W=0.0
function DB_diag_w takes integer frame returns real
    local framehandle f=DB_fh(frame)
    if f==null then
        return 0.0
    endif
    return BlzFrameGetWidth(f)
endfunction
function DB_diag_tick takes nothing returns nothing
    local string s
    set DB_diag_n=DB_diag_n+1
    if GetLocalPlayer()!=Player(0) then
        return
    endif
    set s="[DIAG] w="+I2S(BlzGetLocalClientWidth())+" h="+I2S(BlzGetLocalClientHeight())
    if DB_larga_ok then
        set s=s+" ok=1"
    else
        set s=s+" ok=0"
    endif
    set s=s+" sx="+R2S(DB_larga_sx)+" dx="+R2S(DB_larga_dx)
    if DB_ui_escondida then
        set s=s+" esc=1"
    else
        set s=s+" esc=0"
    endif
    set s=s+" pai="+DB_larga_pai_nome
    set s=s+" L="+R2S(DB_diag_L)+" W="+R2S(DB_diag_W)
    set s=s+" sideW="+R2S(DB_diag_w(DB_diag_side))+" gaugeW="+R2S(DB_diag_w(DB_diag_gauge))
    call DisplayTimedTextToPlayer(GetLocalPlayer(), 0.0, 0.0, 5.0, s)
endfunction
function DB_diag_start takes integer side_frame,integer gauge_frame,real screen_l,real screen_w returns nothing
    set DB_diag_side=side_frame
    set DB_diag_gauge=gauge_frame
    set DB_diag_L=screen_l
    set DB_diag_W=screen_w
    set DB_diag_n=0
    call TimerStart(CreateTimer(), 2.0, true, function DB_diag_tick)
endfunction
function DB_larga_fdf takes framehandle f,string tmpl returns nothing
    local real w
    local integer nid
    if f==null or tmpl==null or tmpl=="NP_UIOrigin" or DB_larga_estreito then
        return
    endif
    set nid=DB_fid(f)
    if DB_ui_ht!=null and LoadBoolean(DB_ui_ht, nid, DB_LARGA_ESTREITO) then
        return
    endif
    set w=BlzFrameGetWidth(f)
    if w>0.0 then
        call BlzFrameSetSize(f, w*DB_larga_k(), BlzFrameGetHeight(f))
    endif
endfunction
//{{KK_FIMSE:KK_UI_LARGA}}
//{{KK_SE:KK_UI_FORA}}
constant integer DB_FORA_TIPO=331
constant integer DB_FORA_ESCONDIDO=332
constant boolean DB_FORA_HEROI={{KK_UI_FORA_HEROI}}
integer DB_fora_passo=0
framehandle DB_fora_barra=null
boolean DB_fora_barra_on=false
framehandle array DB_fora_det
boolean array DB_fora_det_on
real DB_fora_hw=0.038
real DB_fora_hh=0.038
integer DB_fora_hp=-1
real DB_fora_hx=0.0
real DB_fora_hy=0.0

function DB_fora_marca takes integer id,integer tipo returns nothing
    if id!=0 then
        call SaveInteger(DB_ui_ht, id, DB_FORA_TIPO, tipo)
    endif
endfunction

function DB_fora_prepara takes nothing returns nothing
    local integer i=0
    if DB_fora_passo!=0 then
        return
    endif
    set DB_fora_passo=1
    call DB_ui_ht_ok()
    call DB_fora_marca(DzFrameGetPortrait(), 1)
    if DB_FORA_HEROI then
        call DB_fora_marca(DB_origin(ORIGIN_FRAME_HERO_BUTTON, 0), 2)
        if DB_fora_barra==null then
            set DB_fora_barra=BlzGetOriginFrame(ORIGIN_FRAME_HERO_BAR, 0)
        endif
    endif
    loop
        exitwhen i>4
        call DB_fora_marca(DB_origin(ORIGIN_FRAME_MINIMAP_BUTTON, i), 3)
        set i=i+1
    endloop
    set DB_fora_det[0]=BlzGetFrameByName("SimpleInfoPanelUnitDetail", 0)
    set DB_fora_det[1]=BlzGetFrameByName("SimpleInfoPanelBuildingDetail", 0)
    set DB_fora_det[2]=BlzGetFrameByName("SimpleInfoPanelItemDetail", 0)
    set DB_fora_det[3]=BlzGetFrameByName("SimpleInfoPanelDestructableDetail", 0)
    set DB_fora_det[4]=BlzGetFrameByName("SimpleInfoPanelCargoDetail", 0)
    set i=0
    loop
        exitwhen i>4
        if DB_fora_det[i]!=null then
            call DB_fora_marca(DB_fid(DB_fora_det[i]), 10+i)
        endif
        set i=i+1
    endloop
endfunction

function DB_fora_eh takes integer frame returns boolean
    if frame==0 or DB_ui_ht==null then
        return false
    endif
    return LoadInteger(DB_ui_ht, frame, DB_FORA_TIPO)!=0
endfunction

function DB_fora_teste takes integer point,real x,real y,real w,real h returns boolean
    local real esq
    local real topo
    if point<0 or point>8 then
        return false
    endif
    set esq=x-I2R(ModuloInteger(point, 3))*w*0.5
    set topo=y+I2R(point/3)*h*0.5
    return esq+w<=0.0005 or esq>=0.7995 or topo<=0.0005 or topo-h>=0.5995
endfunction

function DB_fora_barra_some takes nothing returns nothing
    if DB_fora_barra!=null then
        call BlzFrameClearAllPoints(DB_fora_barra)
        call BlzFrameSetAbsPoint(DB_fora_barra, FRAMEPOINT_TOPLEFT, 0.0, -0.2)
        call BlzFrameSetVisible(DB_fora_barra, false)
    endif
endfunction

function DB_fora_tique takes nothing returns nothing
    local integer i=0
    if DB_fora_barra_on and DB_fora_barra!=null and BlzFrameIsVisible(DB_fora_barra) then
        call DB_fora_barra_some()
    endif
    loop
        exitwhen i>4
        if DB_fora_det_on[i] and DB_fora_det[i]!=null and BlzFrameIsVisible(DB_fora_det[i]) then
            call BlzFrameSetVisible(DB_fora_det[i], false)
        endif
        set i=i+1
    endloop
endfunction

function DB_fora_ponto takes integer frame,framehandle f,integer point,real x,real y returns boolean
    local integer t=LoadInteger(DB_ui_ht, frame, DB_FORA_TIPO)
    if t==1 then
        if DB_fora_teste(point, x, y, 0.09, 0.12) then
            call BlzFrameClearAllPoints(f)
            call BlzFrameSetAbsPoint(f, FRAMEPOINT_CENTER, -1.0, -1.0)
            call BlzFrameSetSize(f, 0.0001, 0.0001)
            return true
        endif
    elseif t==2 then
        if DB_fora_teste(point, x, y, DB_fora_hw, DB_fora_hh) then
            set DB_fora_hp=-1
            set DB_fora_barra_on=true
            call DB_fora_barra_some()
            return true
        endif
    elseif t==3 then
        if DB_fora_teste(point, x, y, 0.03, 0.03) then
            call BlzFrameSetVisible(f, false)
            call BlzFrameClearAllPoints(f)
            call BlzFrameSetAbsPoint(f, FRAMEPOINT_CENTER, -1.0, -1.0)
            call SaveBoolean(DB_ui_ht, frame, DB_FORA_ESCONDIDO, true)
            return true
        endif
        if LoadBoolean(DB_ui_ht, frame, DB_FORA_ESCONDIDO) then
            call RemoveSavedBoolean(DB_ui_ht, frame, DB_FORA_ESCONDIDO)
            call BlzFrameClearAllPoints(f)
            call BlzFrameSetVisible(f, true)
        endif
    elseif t>=10 and t<=14 then
        if DB_fora_teste(point, x, y, 0.19, 0.115) then
            set DB_fora_det_on[t-10]=true
            call BlzFrameSetVisible(f, false)
            return true
        endif
        if DB_fora_det_on[t-10] then
            set DB_fora_det_on[t-10]=false
            call BlzFrameSetVisible(f, true)
        endif
    endif
    return false
endfunction

function DB_fora_heroi_aplica takes nothing returns nothing
    if DB_fora_hp<0 or DB_fora_barra==null then
        return
    endif
    if DB_fora_barra_on then
        set DB_fora_barra_on=false
        call BlzFrameSetVisible(DB_fora_barra, true)
    endif
    call BlzFrameClearAllPoints(DB_fora_barra)
    call BlzFrameSetAbsPoint(DB_fora_barra, FRAMEPOINT_TOPLEFT, DB_fora_hx-I2R(ModuloInteger(DB_fora_hp, 3))*DB_fora_hw*0.5, DB_fora_hy+I2R(DB_fora_hp/3)*DB_fora_hh*0.5)
endfunction

function DB_fora_heroi takes integer frame,integer point,boolean absoluto,integer relativeFrame,integer relativePoint,real x,real y returns boolean
    if frame==0 or DB_ui_ht==null or LoadInteger(DB_ui_ht, frame, DB_FORA_TIPO)!=2 or point<0 or point>8 then
        return false
    endif
    if not absoluto then
        if relativeFrame==0 or relativeFrame!=DzGetGameUI() then
            return false
        endif
        set x=I2R(ModuloInteger(relativePoint, 3))*0.4+x
        set y=0.6-I2R(relativePoint/3)*0.3+y
    endif
    set DB_fora_hp=point
    set DB_fora_hx=x
    set DB_fora_hy=y
    call DB_fora_heroi_aplica()
    return true
endfunction

function DB_fora_tamanho takes integer frame,real w,real h returns nothing
    if frame!=0 and w>0.0 and h>0.0 and DB_ui_ht!=null and LoadInteger(DB_ui_ht, frame, DB_FORA_TIPO)==2 then
        set DB_fora_hw=w
        set DB_fora_hh=h
        call DB_fora_heroi_aplica()
    endif
endfunction
//{{KK_FIMSE:KK_UI_FORA}}
//{{KK_SE:KK_UI_COMANDO_ESCALA}}
constant integer DB_CMD_N=333
framehandle array DB_cmd_ancora
boolean array DB_cmd_tem
integer array DB_cmd_p
real array DB_cmd_x
real array DB_cmd_y
real array DB_cmd_w
real array DB_cmd_h
boolean DB_cmd_pronto=false

function DB_cmd_marca takes nothing returns nothing
    local integer i=0
    local integer id
    call DB_ui_ht_ok()
    loop
        exitwhen i>11
        set id=DB_comando_nome(i)
        if id!=0 then
            call SaveInteger(DB_ui_ht, id, DB_CMD_N, i+1)
        endif
        set i=i+1
    endloop
endfunction

function DB_cmd_aplica takes integer i returns nothing
    local framehandle f
    if not DB_cmd_pronto or DB_cmd_h[i]<=0.0 or DB_cmd_ancora[i]==null then
        return
    endif
    set f=DB_fh(DB_comando_nome(i))
    if f==null then
        return
    endif
    call BlzFrameSetSize(f, 0.039, 0.039)
    call BlzFrameSetScale(f, DB_cmd_h[i]/0.039)
    if DB_cmd_tem[i] then
        call BlzFrameClearAllPoints(DB_cmd_ancora[i])
        call BlzFrameSetAbsPoint(DB_cmd_ancora[i], FRAMEPOINT_CENTER, DB_cmd_x[i]+(1.0-I2R(ModuloInteger(DB_cmd_p[i], 3)))*DB_cmd_w[i]*0.5, DB_cmd_y[i]-(1.0-I2R(DB_cmd_p[i]/3))*DB_cmd_h[i]*0.5)
        call BlzFrameClearAllPoints(f)
        call BlzFrameSetPoint(f, FRAMEPOINT_CENTER, DB_cmd_ancora[i], FRAMEPOINT_CENTER, 0.0, 0.0)
    endif
    set f=null
endfunction

function DB_cmd_prepara takes nothing returns nothing
    local integer i=0
    local framehandle pai=BlzGetOriginFrame(ORIGIN_FRAME_SIMPLE_UI_PARENT, 0)
    call DB_cmd_marca()
    loop
        exitwhen i>11
        set DB_cmd_ancora[i]=BlzCreateFrameByType("SIMPLEFRAME", "KKAncoraComando", pai, "", i)
        if DB_cmd_ancora[i]!=null then
            call BlzFrameSetSize(DB_cmd_ancora[i], 0.001, 0.001)
        endif
        set i=i+1
    endloop
    set DB_cmd_pronto=true
    set i=0
    loop
        exitwhen i>11
        call DB_cmd_aplica(i)
        set i=i+1
    endloop
    set pai=null
endfunction

function DB_cmd_ponto takes integer frame,integer point,boolean absoluto,integer relativeFrame,integer relativePoint,real x,real y returns boolean
    local integer i
    if frame==0 or point<0 or point>8 or DB_ui_ht==null then
        return false
    endif
    set i=LoadInteger(DB_ui_ht, frame, DB_CMD_N)-1
    if i<0 then
        return false
    endif
    if not absoluto then
        if relativeFrame==0 or relativeFrame!=DzGetGameUI() then
            set DB_cmd_tem[i]=false
            return false
        endif
        set x=I2R(ModuloInteger(relativePoint, 3))*0.4+x
        set y=0.6-I2R(relativePoint/3)*0.3+y
    endif
    set DB_cmd_tem[i]=true
    set DB_cmd_p[i]=point
    set DB_cmd_x[i]=x
    set DB_cmd_y[i]=y
    if DB_cmd_pronto and DB_cmd_h[i]>0.0 and DB_cmd_ancora[i]!=null then
        call DB_cmd_aplica(i)
        return true
    endif
    return false
endfunction

function DB_cmd_tamanho takes integer frame,real w,real h returns boolean
    local integer i
    if frame==0 or w<=0.0 or h<=0.0 or DB_ui_ht==null then
        return false
    endif
    set i=LoadInteger(DB_ui_ht, frame, DB_CMD_N)-1
    if i<0 then
        return false
    endif
    set DB_cmd_w[i]=w
    set DB_cmd_h[i]=h
    if not DB_cmd_pronto or DB_cmd_ancora[i]==null then
        return false
    endif
    call DB_cmd_aplica(i)
    return true
endfunction
//{{KK_FIMSE:KK_UI_COMANDO_ESCALA}}
//{{KK_SE:KK_UI_MINI_TAMANHO}}
integer DB_mt_id=0
framehandle DB_mt_fh=null
boolean array DB_mt_tem
real array DB_mt_x
real array DB_mt_y
real DB_mt_w=0.0
real DB_mt_h=0.0
real DB_mt_ex=0.0
real DB_mt_ey=0.0
integer DB_mt_voltas=0
integer DB_mt_n=0

function DB_mt_aplica takes nothing returns nothing
    if DB_mt_fh==null or DB_mt_w<=0.0 or DB_mt_h<=0.0 then
        return
    endif
    call BlzFrameClearAllPoints(DB_mt_fh)
    call BlzFrameSetSize(DB_mt_fh, DB_mt_w, DB_mt_h)
    call BlzFrameSetAbsPoint(DB_mt_fh, FRAMEPOINT_BOTTOMLEFT, DB_mt_ex, DB_mt_ey)
    call BlzFrameSetAbsPoint(DB_mt_fh, FRAMEPOINT_TOPRIGHT, DB_mt_ex+DB_mt_w, DB_mt_ey+DB_mt_h)
endfunction

function DB_mt_confere takes nothing returns nothing
    if DB_mt_fh==null or DB_mt_w<=0.0 or DB_mt_n>=60 then
        return
    endif
    set DB_mt_voltas=DB_mt_voltas+1
    if DB_mt_voltas<=4 or BlzFrameGetWidth(DB_mt_fh)>DB_mt_w+0.01 then
        set DB_mt_n=DB_mt_n+1
        call DB_mt_aplica()
    endif
endfunction

function DB_mt_prepara takes nothing returns nothing
    if DB_mt_id==0 then
        set DB_mt_id=DB_origin(ORIGIN_FRAME_MINIMAP, 0)
    endif
    call TimerStart(CreateTimer(), 0.5, true, function DB_mt_confere)
endfunction

function DB_mt_limpa takes integer frame returns nothing
    local integer i=0
    if frame==0 or frame!=DB_mt_id then
        return
    endif
    loop
        exitwhen i>8
        set DB_mt_tem[i]=false
        set i=i+1
    endloop
    set DB_mt_w=0.0
    set DB_mt_h=0.0
endfunction

function DB_mt_ponto takes integer frame,framehandle f,integer point,boolean absoluto,integer relativeFrame,integer relativePoint,real x,real y returns boolean
    if frame==0 or point<0 or point>8 then
        return false
    endif
    if frame!=DB_mt_id then
        return false
    endif
    if not absoluto then
        if relativeFrame==0 or relativeFrame!=DzGetGameUI() then
            return false
        endif
        set x=I2R(ModuloInteger(relativePoint, 3))*0.4+x
        set y=0.6-I2R(relativePoint/3)*0.3+y
    endif
    set DB_mt_fh=f
    set DB_mt_tem[point]=true
    set DB_mt_x[point]=x
    set DB_mt_y[point]=y
    if DB_mt_tem[6] and DB_mt_tem[2] and DB_mt_x[2]-DB_mt_x[6]>0.01 and DB_mt_y[2]-DB_mt_y[6]>0.01 then
        set DB_mt_ex=DB_mt_x[6]
        set DB_mt_ey=DB_mt_y[6]
        set DB_mt_w=DB_mt_x[2]-DB_mt_x[6]
        set DB_mt_h=DB_mt_y[2]-DB_mt_y[6]
    elseif DB_mt_tem[0] and DB_mt_tem[8] and DB_mt_x[8]-DB_mt_x[0]>0.01 and DB_mt_y[0]-DB_mt_y[8]>0.01 then
        set DB_mt_ex=DB_mt_x[0]
        set DB_mt_ey=DB_mt_y[8]
        set DB_mt_w=DB_mt_x[8]-DB_mt_x[0]
        set DB_mt_h=DB_mt_y[0]-DB_mt_y[8]
    else
        return false
    endif
    set DB_mt_voltas=0
    call DB_mt_aplica()
    return true
endfunction
//{{KK_FIMSE:KK_UI_MINI_TAMANHO}}
function DzFrameSetSize takes integer frame,real w,real h returns nothing
    local framehandle f=DB_fh(frame)
    //{{KK_SE:KK_UI_MSG}}
    local real fax=0.0
    local real faw=0.0
    if DB_eh_msg(frame) then
        if w>=0.02 and w<=0.6 and h>=0.02 and h<=0.5 then
            call SaveReal(DB_msg_ht, frame, 1, w)
            call SaveReal(DB_msg_ht, frame, 2, h)
            if f!=null and LoadBoolean(DB_msg_ht, frame, 3) and LoadBoolean(DB_msg_ht, frame, 4) then
                set fax=DB_msg_lx(LoadReal(DB_msg_ht, frame, 6))
                set faw=w*DB_msg_lk()
                call BlzFrameClearAllPoints(f)
                call BlzFrameSetSize(f, faw, h)
                call BlzFrameSetAbsPoint(f, DB_p(LoadInteger(DB_msg_ht, frame, 5)), fax, LoadReal(DB_msg_ht, frame, 7))
                call RemoveSavedBoolean(DB_msg_ht, frame, 3)
                call RemoveSavedBoolean(DB_msg_ht, frame, 4)
            endif
        endif
        return
    endif
    //{{KK_FIMSE:KK_UI_MSG}}
    if f!=null then
        //{{KK_SE:KK_UI_LARGA}}
        if not DB_larga_4x3(frame) then
            set w=w*DB_larga_k()
        endif
        set w=w*DB_larga_f(frame)
        //{{KK_FIMSE:KK_UI_LARGA}}
        //{{KK_SE:KK_UI_FORA}}
        call DB_fora_tamanho(frame, w, h)
        //{{KK_FIMSE:KK_UI_FORA}}
        //{{KK_SE:KK_UI_COMANDO_ESCALA}}
        if DB_cmd_tamanho(frame, w, h) then
            return
        endif
        //{{KK_FIMSE:KK_UI_COMANDO_ESCALA}}
        //{{KK_SE:KK_UI_IGUAL}}
        if DB_ui_ht!=null and LoadBoolean(DB_ui_ht, frame, DB_UI_NOSSO) and w>0.0 and h>0.0 then
            if HaveSavedReal(DB_ui_ht, frame, DB_UI_IG_W) and DB_ui_ig_igual(LoadReal(DB_ui_ht, frame, DB_UI_IG_W), w) and DB_ui_ig_igual(LoadReal(DB_ui_ht, frame, DB_UI_IG_H), h) then
                return
            endif
            call SaveReal(DB_ui_ht, frame, DB_UI_IG_W, w)
            call SaveReal(DB_ui_ht, frame, DB_UI_IG_H, h)
        endif
        //{{KK_FIMSE:KK_UI_IGUAL}}
        call BlzFrameSetSize(f, w, h)
    endif
endfunction

function DzFrameGetHeight takes integer frame returns real
    local framehandle f=DB_fh(frame)
    if f!=null then
        return BlzFrameGetHeight(f)
    endif
    return 0.0
endfunction

function DzFrameSetTexture takes integer frame,string texture,integer flag returns nothing
    local framehandle f=DB_fh(frame)
    if f!=null then
        if texture==null then
            set texture=""
        endif
        if DB_ui_ht!=null and LoadBoolean(DB_ui_ht, frame, DB_UI_NOSSO) then
            if LoadInteger(DB_ui_ht, frame, DB_UI_TEX_FLAG)==flag and HaveSavedString(DB_ui_ht, frame, DB_UI_TEX) and LoadStr(DB_ui_ht, frame, DB_UI_TEX)==texture then
                return
            endif
            call SaveStr(DB_ui_ht, frame, DB_UI_TEX, texture)
            call SaveInteger(DB_ui_ht, frame, DB_UI_TEX_FLAG, flag)
        endif
        call BlzFrameSetTexture(f, texture, flag, true)
    endif
endfunction

function DzFrameSetFont takes integer frame,string fileName,real height,integer flag returns nothing
    local framehandle f=DB_fh(frame)
    //{{KK_SE:KK_UI_MSG}}
    if DB_eh_msg(frame) then
        return
    endif
    //{{KK_FIMSE:KK_UI_MSG}}
    if f!=null then
        //{{KK_SE:KK_UI_IGUAL}}
        if DB_ui_ig_mesma_fonte(frame, fileName, height, flag) then
            return
        endif
        //{{KK_FIMSE:KK_UI_IGUAL}}
        //{{KK_SE:KK_UI_TEXTO}}
        if DB_ui_ht!=null and LoadBoolean(DB_ui_ht, frame, DB_TXT_MOLDE) then
            if height>=0.004 and height<=0.05 then
                call BlzFrameSetScale(f, height/DB_TXT_ALTURA)
            endif
            return
        endif
        //{{KK_FIMSE:KK_UI_TEXTO}}
        if fileName==null then
            call BlzFrameSetFont(f, "", height, flag)
        else
            call BlzFrameSetFont(f, fileName, height, flag)
        endif
    endif
endfunction

//{{KK_SE:KK_DZ_REAL}}
hashtable DB_alinha_ht=InitHashtable()

//{{KK_FIMSE:KK_DZ_REAL}}
function DzFrameSetTextAlignment takes integer frame,integer align returns nothing
    local framehandle f=DB_fh(frame)
    local textaligntype v=TEXT_JUSTIFY_MIDDLE
    local textaligntype h=TEXT_JUSTIFY_CENTER
    local integer dh
    local integer dv
    if f==null then
        return
    endif
    //{{KK_SE:KK_UI_IGUAL}}
    if DB_ui_ht!=null and LoadBoolean(DB_ui_ht, frame, DB_UI_NOSSO) then
        if HaveSavedInteger(DB_ui_ht, frame, DB_UI_IG_ALI) and LoadInteger(DB_ui_ht, frame, DB_UI_IG_ALI)==align then
            return
        endif
        call SaveInteger(DB_ui_ht, frame, DB_UI_IG_ALI, align)
    endif
    //{{KK_FIMSE:KK_UI_IGUAL}}
    //{{KK_SE:KK_DZ_REAL}}
    set dv=LoadInteger(DB_alinha_ht, frame, 0)
    set dh=LoadInteger(DB_alinha_ht, frame, 1)
    if ModuloInteger(align, 2)==1 then
        set dv=1
    elseif ModuloInteger(align/2, 2)==1 then
        set dv=2
    elseif ModuloInteger(align/4, 2)==1 then
        set dv=3
    endif
    if ModuloInteger(align/8, 2)==1 then
        set dh=1
    elseif ModuloInteger(align/16, 2)==1 then
        set dh=2
    elseif ModuloInteger(align/32, 2)==1 then
        set dh=3
    endif
    call SaveInteger(DB_alinha_ht, frame, 0, dv)
    call SaveInteger(DB_alinha_ht, frame, 1, dh)
    if dv==1 then
        set v=TEXT_JUSTIFY_TOP
    elseif dv==3 then
        set v=TEXT_JUSTIFY_BOTTOM
    endif
    if dh==1 then
        set h=TEXT_JUSTIFY_LEFT
    elseif dh==3 then
        set h=TEXT_JUSTIFY_RIGHT
    endif
    call BlzFrameSetTextAlignment(f, v, h)
    return
    //{{KK_FIMSE:KK_DZ_REAL}}
    if align>=11 then
        set dh=align/10-(align/100)*10
        set dv=align-(align/10)*10
        if dh==1 then
            set h=TEXT_JUSTIFY_LEFT
        elseif dh==3 then
            set h=TEXT_JUSTIFY_RIGHT
        endif
        if dv==1 then
            set v=TEXT_JUSTIFY_TOP
        elseif dv==3 then
            set v=TEXT_JUSTIFY_BOTTOM
        endif
    elseif align==0 then
        set v=TEXT_JUSTIFY_TOP
    elseif align==2 then
        set v=TEXT_JUSTIFY_BOTTOM
    elseif align==3 then
        set h=TEXT_JUSTIFY_LEFT
    elseif align==5 then
        set h=TEXT_JUSTIFY_RIGHT
    endif
    call BlzFrameSetTextAlignment(f, v, h)
endfunction

function DB_borda_direita takes nothing returns real
    local integer w
    local integer h
    local real prop
    if DB_pad_dir>=0.0 then
        return DB_pad_dir
    endif
    set w=BlzGetLocalClientWidth()
    set h=BlzGetLocalClientHeight()
    if h<=0 or w<=0 then
        return 0.0
    endif
    set DB_pad_dir=0.0
    set prop=I2R(w)/I2R(h)
    if prop>4.0/3.0 then
        set DB_pad_dir=0.4*(prop/(4.0/3.0)-1.0)
    endif
    if DB_pad_dir>0.30 then
        set DB_pad_dir=0.30
    endif
    return DB_pad_dir
endfunction

//{{KK_SE:KK_UI_CICLO}}
hashtable DB_anc_ht=null
integer DB_anc_marca=0
integer DB_anc_desfeitos=0

function DB_anc_grava takes integer f,integer p,integer r,integer rp,real x,real y returns nothing
    local integer n
    local integer k=0
    if DB_anc_ht==null then
        set DB_anc_ht=InitHashtable()
    endif
    call SaveBoolean(DB_anc_ht, f, 340+p, true)
    if r!=0 then
        call SaveBoolean(DB_anc_ht, r, 398, true)
        set n=LoadInteger(DB_anc_ht, f, 397)
        loop
            exitwhen k>=n or LoadInteger(DB_anc_ht, f, 380+k)==p
            set k=k+1
        endloop
        if k>=n then
            call SaveInteger(DB_anc_ht, f, 380+n, p)
            call SaveInteger(DB_anc_ht, f, 397, n+1)
        endif
    endif
    call SaveInteger(DB_anc_ht, f, 300+p, r)
    call SaveInteger(DB_anc_ht, f, 310+p, rp)
    call SaveReal(DB_anc_ht, f, 320+p, x)
    call SaveReal(DB_anc_ht, f, 330+p, y)
endfunction

function DB_anc_limpa takes integer f returns nothing
    local integer p=0
    if DB_anc_ht==null then
        return
    endif
    loop
        exitwhen p>8
        call RemoveSavedBoolean(DB_anc_ht, f, 340+p)
        set p=p+1
    endloop
    call RemoveSavedInteger(DB_anc_ht, f, 397)
endfunction

function DB_anc_alcanca takes integer de,integer alvo,integer prof returns boolean
    local integer p
    local integer k=0
    local integer n
    if de==alvo then
        return true
    endif
    if de==0 or prof>24 or DB_anc_ht==null then
        return false
    endif
    set n=LoadInteger(DB_anc_ht, de, 397)
    if n==0 then
        return false
    endif
    if LoadInteger(DB_anc_ht, de, 399)==DB_anc_marca then
        return false
    endif
    call SaveInteger(DB_anc_ht, de, 399, DB_anc_marca)
    loop
        exitwhen k>=n
        set p=LoadInteger(DB_anc_ht, de, 380+k)
        if LoadBoolean(DB_anc_ht, de, 340+p) then
            if DB_anc_alcanca(LoadInteger(DB_anc_ht, de, 300+p), alvo, prof+1) then
                return true
            endif
        endif
        set k=k+1
    endloop
    return false
endfunction

function DB_anc_desfaz takes integer f,integer r returns nothing
    local integer p=0
    local integer q
    local integer rr
    local integer rq
    local real x2
    local real y2
    local framehandle h=DB_fh(r)
    loop
        exitwhen p>8
        if LoadBoolean(DB_anc_ht, r, 340+p) and LoadInteger(DB_anc_ht, r, 300+p)==f then
            set q=LoadInteger(DB_anc_ht, r, 310+p)
            if LoadBoolean(DB_anc_ht, f, 340+q) and LoadInteger(DB_anc_ht, f, 300+q)!=r and h!=null then
                set rr=LoadInteger(DB_anc_ht, f, 300+q)
                set rq=LoadInteger(DB_anc_ht, f, 310+q)
                set x2=LoadReal(DB_anc_ht, r, 320+p)+LoadReal(DB_anc_ht, f, 320+q)
                set y2=LoadReal(DB_anc_ht, r, 330+p)+LoadReal(DB_anc_ht, f, 330+q)
                if rr==0 then
                    call BlzFrameSetAbsPoint(h, DB_p(p), x2, y2)
                elseif DB_fh(rr)!=null then
                    call BlzFrameSetPoint(h, DB_p(p), DB_fh(rr), DB_p(rq), x2, y2)
                endif
                call DB_anc_grava(r, p, rr, rq, x2, y2)
                set DB_anc_desfeitos=DB_anc_desfeitos+1
            endif
        endif
        set p=p+1
    endloop
    set h=null
endfunction

function DB_anc_pode takes integer frame,integer relativeFrame returns boolean
    if relativeFrame==0 or DB_anc_ht==null then
        return true
    endif
    if relativeFrame!=frame and not LoadBoolean(DB_anc_ht, frame, 398) then
        return true
    endif
    set DB_anc_marca=DB_anc_marca+1
    if not DB_anc_alcanca(relativeFrame, frame, 0) then
        return true
    endif
    call DB_anc_desfaz(frame, relativeFrame)
    set DB_anc_marca=DB_anc_marca+1
    return not DB_anc_alcanca(relativeFrame, frame, 0)
endfunction
//{{KK_FIMSE:KK_UI_CICLO}}

//{{KK_SE:KK_UI_PAINEL}}
constant integer DB_SIMPLES_JOGO=311
constant integer DB_SIMPLES_FORA=312
constant integer DB_SIMPLES_DONO=313

function DB_painel_dono takes string name,integer id returns string
    if name!="InfoPanelIconLabel" and name!="InfoPanelIconValue" and name!="InfoPanelIconBackdrop" then
        return ""
    endif
    if id==0 or id==1 then
        return "SimpleInfoPanelIconDamage"
    elseif id==2 then
        return "SimpleInfoPanelIconArmor"
    elseif id==3 then
        return "SimpleInfoPanelIconRank"
    elseif id==4 then
        return "SimpleInfoPanelIconFood"
    elseif id==5 then
        return "SimpleInfoPanelIconGold"
    elseif id==6 then
        return "SimpleInfoPanelIconHero"
    elseif id==7 then
        return "SimpleInfoPanelIconAlly"
    endif
    return ""
endfunction

function DB_painel_grava takes integer frame,string name,integer id returns nothing
    local string dono
    if frame==0 or name==null then
        return
    endif
    call DB_ui_ht_ok()
    call SaveBoolean(DB_ui_ht, frame, DB_SIMPLES_JOGO, true)
    set dono=DB_painel_dono(name, id)
    if dono!="" then
        call SaveInteger(DB_ui_ht, frame, DB_SIMPLES_DONO, DB_fid(BlzGetFrameByName(dono, id)))
    endif
endfunction

function DB_painel_volta takes integer frame,framehandle f returns nothing
    if DB_ui_ht!=null and LoadBoolean(DB_ui_ht, frame, DB_SIMPLES_FORA) then
        call RemoveSavedBoolean(DB_ui_ht, frame, DB_SIMPLES_FORA)
        call BlzFrameClearAllPoints(f)
    endif
endfunction

function DzFrameSimpleBindFrame takes integer simple,integer frame returns integer
    local framehandle f=DB_fh(frame)
    local framehandle s=DB_fh(simple)
    local framehandle p=null
    if f==null or s==null then
        return 0
    endif
    if DB_ui_ht!=null and HaveSavedInteger(DB_ui_ht, simple, DB_SIMPLES_DONO) then
        set p=DB_fh(LoadInteger(DB_ui_ht, simple, DB_SIMPLES_DONO))
    endif
    if p==null then
        set p=s
    endif
    call BlzFrameSetParent(f, p)
    call BlzFrameSetVisible(f, true)
    return frame
endfunction

function DzFrameSimpleUnBindFrame takes integer frame returns nothing
    local framehandle f=DB_fh(frame)
    if f!=null then
        call BlzFrameSetParent(f, BlzGetOriginFrame(ORIGIN_FRAME_GAME_UI, 0))
    endif
endfunction
//{{KK_FIMSE:KK_UI_PAINEL}}

integer DB_dica_id=-1
integer DB_dica_id2=-1

function DzFrameSetPoint takes integer frame,integer point,integer relativeFrame,integer relativePoint,real x,real y returns nothing
    local framehandle f=DB_fh(frame)
    local framehandle r=DB_fh(relativeFrame)
    local real pad
    local real mx
    local real my
    local real mw
    local real mh
    local real fx
    local real fw
    if f==null then
        return
    endif
    //{{KK_SE:KK_UI_MSG}}
    if DB_msg_console!=null and f==DB_msg_console then
        if relativeFrame==0 or relativeFrame!=DzGetGameUI() then
            return
        endif
        if x+I2R(ModuloInteger(relativePoint, 3))*0.4<0.0 or x+I2R(ModuloInteger(relativePoint, 3))*0.4>0.8 or y+0.6-I2R(relativePoint/3)*0.3<0.0 or y+0.6-I2R(relativePoint/3)*0.3>0.6 then
            call DB_msg_console_esconde()
            return
        endif
    endif
    //{{KK_FIMSE:KK_UI_MSG}}
    if frame==DB_dica_id or frame==DB_dica_id2 then
        return
    endif
    //{{KK_SE:KK_UI_MSG}}
    if DB_eh_msg(frame) then
        if relativeFrame==0 or relativeFrame!=DzGetGameUI() or not LoadBoolean(DB_msg_ht, frame, 3) then
            return
        endif
        if point!=0 and point!=2 and point!=6 and point!=8 then
            return
        endif
        call SaveReal(DB_msg_ht, frame, 10+point*2, I2R(ModuloInteger(relativePoint, 3))*0.4+x)
        call SaveReal(DB_msg_ht, frame, 11+point*2, 0.6-I2R(relativePoint/3)*0.3+y)
        if point==6 and HaveSavedReal(DB_msg_ht, frame, 14) and HaveSavedReal(DB_msg_ht, frame, 15) then
            set mx=LoadReal(DB_msg_ht, frame, 22)
            set my=LoadReal(DB_msg_ht, frame, 23)
            set mw=LoadReal(DB_msg_ht, frame, 14)-mx
            set mh=LoadReal(DB_msg_ht, frame, 15)-my
        elseif point==2 and HaveSavedReal(DB_msg_ht, frame, 22) and HaveSavedReal(DB_msg_ht, frame, 23) then
            set mx=LoadReal(DB_msg_ht, frame, 22)
            set my=LoadReal(DB_msg_ht, frame, 23)
            set mw=LoadReal(DB_msg_ht, frame, 14)-mx
            set mh=LoadReal(DB_msg_ht, frame, 15)-my
        elseif point==0 and HaveSavedReal(DB_msg_ht, frame, 26) and HaveSavedReal(DB_msg_ht, frame, 27) then
            set mx=LoadReal(DB_msg_ht, frame, 10)
            set my=LoadReal(DB_msg_ht, frame, 27)
            set mw=LoadReal(DB_msg_ht, frame, 26)-mx
            set mh=LoadReal(DB_msg_ht, frame, 11)-my
        elseif point==8 and HaveSavedReal(DB_msg_ht, frame, 10) and HaveSavedReal(DB_msg_ht, frame, 11) then
            set mx=LoadReal(DB_msg_ht, frame, 10)
            set my=LoadReal(DB_msg_ht, frame, 27)
            set mw=LoadReal(DB_msg_ht, frame, 26)-mx
            set mh=LoadReal(DB_msg_ht, frame, 11)-my
        else
            return
        endif
        if mx>=0.0 and my>=0.0 and mx+mw<=0.8 and my+mh<=0.6 and mw>=0.05 and mw<=0.5 and mh>=0.05 and mh<=0.4 then
            set fx=DB_msg_lx(mx)
            set fw=mw*DB_msg_lk()
            call BlzFrameClearAllPoints(f)
            call BlzFrameSetSize(f, fw, mh)
            call BlzFrameSetAbsPoint(f, FRAMEPOINT_BOTTOMLEFT, fx, my)
            call RemoveSavedBoolean(DB_msg_ht, frame, 3)
            call RemoveSavedBoolean(DB_msg_ht, frame, 4)
        endif
        return
    endif
    //{{KK_FIMSE:KK_UI_MSG}}
    //{{KK_SE:KK_UI_FORA}}
    if DB_fora_eh(frame) and relativeFrame!=0 and relativeFrame==DzGetGameUI() and DB_fora_ponto(frame, f, point, I2R(ModuloInteger(relativePoint, 3))*0.4+x, 0.6-I2R(relativePoint/3)*0.3+y) then
        return
    endif
    //{{KK_FIMSE:KK_UI_FORA}}
    //{{KK_SE:KK_UI_PAI}}
    call DB_pai_mostra(frame)
    //{{KK_FIMSE:KK_UI_PAI}}
    //{{KK_SE:KK_UI_PAINEL}}
    call DB_painel_volta(frame, f)
    //{{KK_FIMSE:KK_UI_PAINEL}}
    //{{KK_SE:KK_UI_ANCORA}}
    if r==null and relativeFrame>=DB_ANCORA_BASE and relativeFrame<DB_ANCORA_BASE+DB_ancora_n and DB_ancora_tentativas<80 and DB_ancora_fila_n<256 then
        set DB_ancora_fila_f[DB_ancora_fila_n]=frame
        set DB_ancora_fila_p[DB_ancora_fila_n]=point
        set DB_ancora_fila_r[DB_ancora_fila_n]=relativeFrame
        set DB_ancora_fila_rp[DB_ancora_fila_n]=relativePoint
        set DB_ancora_fila_x[DB_ancora_fila_n]=x
        set DB_ancora_fila_y[DB_ancora_fila_n]=y
        set DB_ancora_fila_n=DB_ancora_fila_n+1
        return
    endif
    //{{KK_FIMSE:KK_UI_ANCORA}}
    if r==null then
        return
    endif
    //{{KK_SE:KK_UI_LARGA}}
    if relativeFrame!=0 and relativeFrame==DzGetGameUI() then
        if DB_larga_4x3(frame) then
            set x=I2R(ModuloInteger(relativePoint, 3))*0.4+x
        else
            set x=DB_lx(I2R(ModuloInteger(relativePoint, 3))*0.4+x)
        endif
        set y=0.6-I2R(relativePoint/3)*0.3+y
        set relativeFrame=0
        set r=null
    else
        if not DB_larga_4x3(frame) then
            set x=x*DB_larga_k()
        endif
        set x=x*DB_larga_f_ref(relativeFrame)
    endif
    call DB_larga_f(frame)
    //{{KK_FIMSE:KK_UI_LARGA}}
    //{{KK_SE:KK_UI_FORA}}
    if DB_fora_heroi(frame, point, r==null, relativeFrame, relativePoint, x, y) then
        return
    endif
    //{{KK_FIMSE:KK_UI_FORA}}
    //{{KK_SE:KK_UI_COMANDO_ESCALA}}
    if DB_cmd_ponto(frame, point, r==null, relativeFrame, relativePoint, x, y) then
        return
    endif
    //{{KK_FIMSE:KK_UI_COMANDO_ESCALA}}
    //{{KK_SE:KK_UI_MINI_TAMANHO}}
    if DB_mt_ponto(frame, f, point, r==null, relativeFrame, relativePoint, x, y) then
        return
    endif
    //{{KK_FIMSE:KK_UI_MINI_TAMANHO}}
    if (relativePoint==2 or relativePoint==5 or relativePoint==8) and relativeFrame!=0 and relativeFrame==DzGetGameUI() then
        set pad=DB_borda_direita()
        if pad>0.0 and DB_fundo_tela!=null and not LoadBoolean(DB_ui_ht, frame, 3) then
            call BlzFrameSetParent(f, DB_fundo_tela)
            call SaveBoolean(DB_ui_ht, frame, 3, true)
        endif
        if LoadBoolean(DB_ui_ht, frame, 3) then
            set x=x+pad
        endif
    endif
    //{{KK_SE:KK_UI_CICLO}}
    if r!=null and not DB_anc_pode(frame, relativeFrame) then
        return
    endif
    if r!=null then
        call DB_anc_grava(frame, point, relativeFrame, relativePoint, x, y)
    else
        call DB_anc_grava(frame, point, 0, point, x, y)
    endif
    //{{KK_FIMSE:KK_UI_CICLO}}
    if r!=null then
        call BlzFrameSetPoint(f, DB_p(point), r, DB_p(relativePoint), x, y)
    else
        call BlzFrameSetAbsPoint(f, DB_p(point), x, y)
    endif
endfunction

function DzFrameSetAbsolutePoint takes integer frame,integer point,real x,real y returns nothing
    local framehandle f=DB_fh(frame)
    local real fax=0.0
    local real faw=0.0
    //{{KK_SE:KK_UI_MSG}}
    if DB_eh_msg(frame) then
        if f!=null and point>=0 and point<=8 and x>=0.0 and x<=0.8 and y>=0.0 and y<=0.6 and LoadBoolean(DB_msg_ht, frame, 3) then
            if HaveSavedReal(DB_msg_ht, frame, 1) and HaveSavedReal(DB_msg_ht, frame, 2) then
                set fax=DB_msg_lx(x)
                set faw=LoadReal(DB_msg_ht, frame, 1)*DB_msg_lk()
                call BlzFrameClearAllPoints(f)
                call BlzFrameSetSize(f, faw, LoadReal(DB_msg_ht, frame, 2))
                call BlzFrameSetAbsPoint(f, DB_p(point), fax, y)
                call RemoveSavedBoolean(DB_msg_ht, frame, 3)
                call RemoveSavedBoolean(DB_msg_ht, frame, 4)
            else
                call SaveBoolean(DB_msg_ht, frame, 4, true)
                call SaveInteger(DB_msg_ht, frame, 5, point)
                call SaveReal(DB_msg_ht, frame, 6, x)
                call SaveReal(DB_msg_ht, frame, 7, y)
            endif
        endif
        return
    endif
    //{{KK_FIMSE:KK_UI_MSG}}
    if f!=null then
        //{{KK_SE:KK_UI_MSG}}
        if DB_msg_console!=null and f==DB_msg_console then
            if x<0.0 or x>0.8 or y<0.0 or y>0.6 then
                call DB_msg_console_esconde()
                return
            endif
        endif
        //{{KK_FIMSE:KK_UI_MSG}}
        if frame==DB_dica_id or frame==DB_dica_id2 then
            return
        endif
        //{{KK_SE:KK_UI_FORA}}
        if DB_fora_eh(frame) and DB_fora_ponto(frame, f, point, x, y) then
            return
        endif
        //{{KK_FIMSE:KK_UI_FORA}}
        //{{KK_SE:KK_UI_PAI}}
        call DB_pai_mostra(frame)
        //{{KK_FIMSE:KK_UI_PAI}}
        //{{KK_SE:KK_UI_PAINEL}}
        call DB_painel_volta(frame, f)
        //{{KK_FIMSE:KK_UI_PAINEL}}
        //{{KK_SE:KK_UI_LARGA}}
        if not DB_larga_4x3(frame) then
            set x=DB_lx(x)
        endif
        //{{KK_FIMSE:KK_UI_LARGA}}
        //{{KK_SE:KK_UI_FORA}}
        if DB_fora_heroi(frame, point, true, 0, 0, x, y) then
            return
        endif
        //{{KK_FIMSE:KK_UI_FORA}}
        //{{KK_SE:KK_UI_COMANDO_ESCALA}}
        if DB_cmd_ponto(frame, point, true, 0, 0, x, y) then
            return
        endif
        //{{KK_FIMSE:KK_UI_COMANDO_ESCALA}}
        //{{KK_SE:KK_UI_MINI_TAMANHO}}
        if DB_mt_ponto(frame, f, point, true, 0, 0, x, y) then
            return
        endif
        //{{KK_FIMSE:KK_UI_MINI_TAMANHO}}
        //{{KK_SE:KK_UI_CICLO}}
        call DB_anc_grava(frame, point, 0, point, x, y)
        //{{KK_FIMSE:KK_UI_CICLO}}
        call BlzFrameSetAbsPoint(f, DB_p(point), x, y)
    endif
endfunction

function DzFrameClearAllPoints takes integer frame returns nothing
    local framehandle f=DB_fh(frame)
    //{{KK_SE:KK_UI_MSG}}
    if DB_eh_msg(frame) then
        call SaveBoolean(DB_msg_ht, frame, 3, true)
        call RemoveSavedBoolean(DB_msg_ht, frame, 4)
        return
    endif
    //{{KK_FIMSE:KK_UI_MSG}}
    if f!=null then
        if frame==DB_dica_id or frame==DB_dica_id2 then
            return
        endif
        //{{KK_SE:KK_UI_CICLO}}
        call DB_anc_limpa(frame)
        //{{KK_FIMSE:KK_UI_CICLO}}
        call BlzFrameClearAllPoints(f)
        //{{KK_SE:KK_UI_MINI_TAMANHO}}
        call DB_mt_limpa(frame)
        //{{KK_FIMSE:KK_UI_MINI_TAMANHO}}
        //{{KK_SE:KK_UI_RETRATO}}
        if frame==DzFrameGetPortrait() then
            call BlzFrameSetAbsPoint(f, FRAMEPOINT_CENTER, -1.0, -1.0)
            call BlzFrameSetSize(f, 0.0001, 0.0001)
        endif
        //{{KK_FIMSE:KK_UI_RETRATO}}
        //{{KK_SE:KK_UI_MINI}}
        if frame==DB_origin(ORIGIN_FRAME_MINIMAP_BUTTON, 0) or frame==DB_origin(ORIGIN_FRAME_MINIMAP_BUTTON, 1) or frame==DB_origin(ORIGIN_FRAME_MINIMAP_BUTTON, 2) or frame==DB_origin(ORIGIN_FRAME_MINIMAP_BUTTON, 3) or frame==DB_origin(ORIGIN_FRAME_MINIMAP_BUTTON, 4) then
            call BlzFrameSetVisible(f, false)
            call BlzFrameSetAbsPoint(f, FRAMEPOINT_CENTER, -1.0, -1.0)
        endif
        //{{KK_FIMSE:KK_UI_MINI}}
        //{{KK_SE:KK_UI_PAINEL}}
        if DB_ui_ht!=null and LoadBoolean(DB_ui_ht, frame, DB_SIMPLES_JOGO) then
            call BlzFrameSetAbsPoint(f, FRAMEPOINT_CENTER, -1.0, -1.0)
            call SaveBoolean(DB_ui_ht, frame, DB_SIMPLES_FORA, true)
        endif
        //{{KK_FIMSE:KK_UI_PAINEL}}
    endif
endfunction

function DzFrameSetAllPoints takes integer frame,integer relativeFrame returns boolean
    local framehandle f=DB_fh(frame)
    local framehandle r=DB_fh(relativeFrame)
    if f==null or r==null then
        return false
    endif
    if frame==DB_dica_id or frame==DB_dica_id2 then
        return false
    endif
    //{{KK_SE:KK_UI_MSG}}
    if DB_eh_msg(frame) then
        return false
    endif
    //{{KK_FIMSE:KK_UI_MSG}}
    //{{KK_SE:KK_UI_PAINEL}}
    call DB_painel_volta(frame, f)
    //{{KK_FIMSE:KK_UI_PAINEL}}
    //{{KK_SE:KK_UI_LARGA}}
    if relativeFrame==DzGetGameUI() then
        call BlzFrameClearAllPoints(f)
        if DB_larga_4x3(frame) then
            call BlzFrameSetAbsPoint(f, FRAMEPOINT_TOPLEFT, 0.0, 0.6)
            call BlzFrameSetAbsPoint(f, FRAMEPOINT_BOTTOMRIGHT, 0.8, 0.0)
        else
            call BlzFrameSetAbsPoint(f, FRAMEPOINT_TOPLEFT, DB_lx(0.0), 0.6)
            call BlzFrameSetAbsPoint(f, FRAMEPOINT_BOTTOMRIGHT, DB_lx(0.8), 0.0)
        endif
        return true
    endif
    //{{KK_FIMSE:KK_UI_LARGA}}
    //{{KK_SE:KK_UI_CICLO}}
    if not DB_anc_pode(frame, relativeFrame) then
        return false
    endif
    call DB_anc_grava(frame, 0, relativeFrame, 0, 0.0, 0.0)
    call DB_anc_grava(frame, 8, relativeFrame, 8, 0.0, 0.0)
    //{{KK_FIMSE:KK_UI_CICLO}}
    call BlzFrameSetAllPoints(f, r)
    return true
endfunction

function DzFrameSetModel takes integer frame,string modelFile,integer modelType,integer flag returns nothing
    local framehandle f=DB_fh(frame)
    if f==null then
        return
    endif
    if modelFile==null then
        call BlzFrameSetModel(f, "", modelType)
    else
        call BlzFrameSetModel(f, modelFile, modelType)
    endif
endfunction

function DzFrameGetParent takes integer frame returns integer
    local framehandle f=DB_fh(frame)
    local framehandle p
    if f==null then
        return 0
    endif
    set p=BlzFrameGetParent(f)
    //{{KK_SE:KK_UI_SISTEMA}}
    if p==null then
        if f==BlzGetOriginFrame(ORIGIN_FRAME_SYSTEM_BUTTON, 0) or f==BlzGetOriginFrame(ORIGIN_FRAME_SYSTEM_BUTTON, 1) or f==BlzGetOriginFrame(ORIGIN_FRAME_SYSTEM_BUTTON, 2) or f==BlzGetOriginFrame(ORIGIN_FRAME_SYSTEM_BUTTON, 3) then
            set p=BlzGetFrameByName("UpperButtonBarFrame", 0)
        endif
    endif
    //{{KK_FIMSE:KK_UI_SISTEMA}}
    return DB_fid(p)
endfunction

function DzFrameGetEnable takes integer frame returns boolean
    local framehandle f=DB_fh(frame)
    if f!=null then
        return BlzFrameGetEnable(f)
    endif
    return false
endfunction

//{{KK_SE:KK_UI_TEXTO}}
boolean DB_txt_toc=false
constant integer DB_TXT_MOLDE=310
constant real DB_TXT_ALTURA=0.010
//{{KK_FIMSE:KK_UI_TEXTO}}

//{{KK_SE:KK_UI_CAIXA}}
//@GLOBALS
hashtable DB_caixa_ht=InitHashtable()
trigger DB_caixa_t=CreateTrigger()
timer DB_caixa_rel=CreateTimer()
boolean DB_caixa_ok=false
boolean DB_caixa_lista=false
integer DB_caixa_calado=0
constant integer DB_CAIXA_E=100
constant integer DB_CAIXA_P=101
constant integer DB_CAIXA_T=102
//@ENDGLOBALS

function DB_caixa_nome takes string nome returns boolean
    local string lista
    local integer i=0
    local integer n
    local integer ini=0
    if not DB_caixa_lista then
        set DB_caixa_lista=true
        set lista="{{KK_UI_CAIXA_1}}"+"{{KK_UI_CAIXA_2}}"+"{{KK_UI_CAIXA_3}}"+"{{KK_UI_CAIXA_4}}"
        set n=StringLength(lista)
        loop
            exitwhen i>n
            if i==n or SubString(lista, i, i+1)=="|" then
                if i>ini then
                    call SaveBoolean(DB_caixa_ht, 0, StringHash(SubString(lista, ini, i)), true)
                endif
                set ini=i+1
            endif
            set i=i+1
        endloop
    endif
    return LoadBoolean(DB_caixa_ht, 0, StringHash(nome))
endfunction

function DB_caixa_pend takes integer id returns integer
    local integer n=LoadInteger(DB_caixa_ht, id, DB_CAIXA_P)
    if n>0 and TimerGetElapsed(DB_caixa_rel)-LoadReal(DB_caixa_ht, id, DB_CAIXA_T)>3.0 then
        set n=0
        call SaveInteger(DB_caixa_ht, id, DB_CAIXA_P, 0)
    endif
    return n
endfunction

function DB_caixa_evento takes nothing returns nothing
    local integer id=GetHandleId(BlzGetTriggerFrame())
    local integer n
    call SaveBoolean(DB_caixa_ht, id, GetPlayerId(GetTriggerPlayer()), BlzGetTriggerFrameEvent()==FRAMEEVENT_CHECKBOX_CHECKED)
    if GetTriggerPlayer()==GetLocalPlayer() then
        set n=DB_caixa_pend(id)
        if n>0 then
            call SaveInteger(DB_caixa_ht, id, DB_CAIXA_P, n-1)
            set DB_caixa_calado=id
        else
            set DB_caixa_calado=0
        endif
    endif
endfunction

function DB_caixa_proprio takes nothing returns boolean
    local framehandle f
    local boolean r
    if DB_caixa_calado==0 then
        return false
    endif
    set f=BlzGetTriggerFrame()
    set r=f!=null and GetHandleId(f)==DB_caixa_calado and (BlzGetTriggerFrameEvent()==FRAMEEVENT_CHECKBOX_CHECKED or BlzGetTriggerFrameEvent()==FRAMEEVENT_CHECKBOX_UNCHECKED)
    set f=null
    return r
endfunction

function DB_caixa_registra takes framehandle f returns nothing
    local integer id
    if f==null then
        return
    endif
    set id=GetHandleId(f)
    if HaveSavedBoolean(DB_caixa_ht, id, DB_CAIXA_E) then
        return
    endif
    call SaveBoolean(DB_caixa_ht, id, DB_CAIXA_E, true)
    if not DB_caixa_ok then
        set DB_caixa_ok=true
        call TriggerAddAction(DB_caixa_t, function DB_caixa_evento)
        call TimerStart(DB_caixa_rel, 1000000.0, false, null)
    endif
    call BlzTriggerRegisterFrameEvent(DB_caixa_t, f, FRAMEEVENT_CHECKBOX_CHECKED)
    call BlzTriggerRegisterFrameEvent(DB_caixa_t, f, FRAMEEVENT_CHECKBOX_UNCHECKED)
endfunction

function DB_caixa_marcada takes integer id returns boolean
    local boolean m=LoadBoolean(DB_caixa_ht, id, GetPlayerId(GetLocalPlayer()))
    if BlzGetTriggerFrame()!=null and GetHandleId(BlzGetTriggerFrame())==id and GetTriggerPlayer()==GetLocalPlayer() then
        if BlzGetTriggerFrameEvent()==FRAMEEVENT_CHECKBOX_CHECKED then
            set m=true
        elseif BlzGetTriggerFrameEvent()==FRAMEEVENT_CHECKBOX_UNCHECKED then
            set m=false
        endif
    endif
    if ModuloInteger(DB_caixa_pend(id), 2)==1 then
        return not m
    endif
    return m
endfunction

function DB_caixa_1d4 takes integer id returns integer
    if id>0 and HaveSavedBoolean(DB_caixa_ht, id, DB_CAIXA_E) then
        return -id
    endif
    return id+468
endfunction

function DB_caixa_e takes integer endereco returns boolean
    return endereco<0 and HaveSavedBoolean(DB_caixa_ht, -endereco, DB_CAIXA_E)
endfunction

function DB_caixa_le takes integer endereco returns integer
    if DB_caixa_marcada(-endereco) then
        return 32
    endif
    return 0
endfunction

function DB_caixa_poe takes integer endereco,integer valor returns nothing
    local framehandle f
    if (BlzBitAnd(valor, 32)!=0)!=DB_caixa_marcada(-endereco) then
        set f=DB_fh(-endereco)
        if f!=null then
            call SaveInteger(DB_caixa_ht, -endereco, DB_CAIXA_P, DB_caixa_pend(-endereco)+1)
            call SaveReal(DB_caixa_ht, -endereco, DB_CAIXA_T, TimerGetElapsed(DB_caixa_rel))
            call BlzFrameClick(f)
        endif
        set f=null
    endif
endfunction

//{{KK_FIMSE:KK_UI_CAIXA}}
function DzCreateFrameByTagName takes string frameType,string name,integer parent,string template,integer id returns integer
    local framehandle p=DB_fh(parent)
    local framehandle f
    local integer nid
    if p==null then
        return 0
    endif
    //{{KK_SE:KK_UI_NOMES_CTX}}
    call DB_nomes_ctx(id)
    //{{KK_FIMSE:KK_UI_NOMES_CTX}}
    //{{KK_SE:KK_UI_NOMES}}
    call DB_nomes_arma()
    //{{KK_FIMSE:KK_UI_NOMES}}
    //{{KK_SE:KK_UI_LARGA}}
    set p=DB_larga_pai(parent, p)
    //{{KK_FIMSE:KK_UI_LARGA}}
    if name==null then
        set name=""
    endif
    if template==null then
        set template=""
    endif
    //{{KK_SE:KK_UI_TEXTO}}
    if frameType=="TEXT" and (template=="" or StringCase(template, false)=="template") then
        if not DB_txt_toc then
            set DB_txt_toc=true
            call BlzLoadTOCFile("devos\\kk_texto.toc")
        endif
        set f=BlzCreateFrame("DevoKKTexto", p, 0, id)
        if f==null then
            set f=BlzCreateFrameByType(frameType, name, p, "DevoKKTexto", id)
        endif
        if f==null then
            return 0
        endif
        set nid=DB_ui_nosso(DB_fid(f))
        call DB_ui_ht_ok()
        call SaveInteger(DB_ui_ht, nid, DB_MUNDO_PAI, parent)
        call SaveInteger(DB_ui_ht, parent, DB_MUNDO_FILHO, nid)
        call SaveBoolean(DB_ui_ht, nid, DB_TXT_MOLDE, true)
        return nid
    endif
    //{{KK_FIMSE:KK_UI_TEXTO}}
    set f=BlzCreateFrameByType(frameType, name, p, template, id)
    if f==null then
        return 0
    endif
    //{{KK_SE:KK_UI_LARGA}}
    call DB_larga_fdf(f, template)
    //{{KK_FIMSE:KK_UI_LARGA}}
    set nid=DB_ui_nosso(DB_fid(f))
    //{{KK_SE:KK_UI_HOVER_SONDA}}
    call DB_ui_ht_ok()
    call SaveBoolean(DB_ui_ht, nid, DB_UI_CRIADO_TIPO, true)
    //{{KK_FIMSE:KK_UI_HOVER_SONDA}}
    //{{KK_SE:KK_UI_CAIXA}}
    if frameType=="GLUECHECKBOX" or frameType=="CHECKBOX" then
        call DB_caixa_registra(f)
    endif
    //{{KK_FIMSE:KK_UI_CAIXA}}
    //{{KK_SE:KK_UI_IGUAL}}
    if DB_ui_ht!=null then
        call SaveInteger(DB_ui_ht, nid, DB_UI_IG_PAI, parent)
    endif
    //{{KK_FIMSE:KK_UI_IGUAL}}
    if frameType=="TEXT" then
        call DB_ui_ht_ok()
        call SaveInteger(DB_ui_ht, nid, DB_MUNDO_PAI, parent)
        call SaveInteger(DB_ui_ht, parent, DB_MUNDO_FILHO, nid)
    endif
    if frameType=="BUTTON" or frameType=="GLUEBUTTON" or frameType=="GLUETEXTBUTTON" then
        call DB_ui_ht_ok()
        call SaveBoolean(DB_ui_ht, nid, 2, true)
        //{{KK_SE:KK_UI_HOVER_SONDA}}
        call SaveBoolean(DB_ui_ht, nid, DB_UI_SD_PODE, true)
        //{{KK_FIMSE:KK_UI_HOVER_SONDA}}
        call DB_ui_foco(f, nid)
        call DB_ui_roda_registra(f, nid)
    elseif frameType=="SIMPLEBUTTON" then
        call DB_ui_ht_ok()
        call SaveBoolean(DB_ui_ht, nid, 2, true)
    elseif frameType=="BACKDROP" then
        call DB_ui_foco_fundo(f, nid)
    endif
    //{{KK_SE:KK_UI_LARGA}}
    call DB_larga_herda(nid, parent)
    //{{KK_FIMSE:KK_UI_LARGA}}
    return nid
endfunction

function DB_cova_passa takes nothing returns nothing
    set DB_cova_agora=DB_cova_agora+1
    loop
        exitwhen DB_cova_ini==DB_cova_fim
        exitwhen DB_cova_agora-DB_cova_tique[DB_cova_ini]<DB_COVA_TIQUES
        if DB_cova[DB_cova_ini]!=null then
            call BlzDestroyFrame(DB_cova[DB_cova_ini])
            set DB_cova[DB_cova_ini]=null
        endif
        set DB_cova_ini=ModuloInteger(DB_cova_ini+1, DB_COVA_TAM)
    endloop
endfunction

function DB_cova_poe takes framehandle f returns nothing
    local integer prox
    if DB_cova_relogio==null then
        call BlzDestroyFrame(f)
        return
    endif
    call BlzFrameSetVisible(f, false)
    set prox=ModuloInteger(DB_cova_fim+1, DB_COVA_TAM)
    if prox==DB_cova_ini then
        if DB_cova[DB_cova_ini]!=null then
            call BlzDestroyFrame(DB_cova[DB_cova_ini])
            set DB_cova[DB_cova_ini]=null
        endif
        set DB_cova_ini=ModuloInteger(DB_cova_ini+1, DB_COVA_TAM)
    endif
    set DB_cova[DB_cova_fim]=f
    set DB_cova_tique[DB_cova_fim]=DB_cova_agora
    set DB_cova_fim=prox
endfunction

function DzDestroyFrame takes integer frame returns nothing
    local framehandle f=DB_fh(frame)
    local integer ev=1
    local trigger t
    if f==null or DB_simples_tipo(frame)!=0 then
        return
    endif
    loop
        exitwhen ev>17
        set t=LoadTriggerHandle(DB_ui_ht, frame, 100+ev)
        if t!=null then
            call FlushChildHashtable(DB_ui_ht, GetHandleId(t))
            call DestroyTrigger(t)
        endif
        set ev=ev+1
    endloop
    set ev=0
    loop
        exitwhen ev>2
        set t=LoadTriggerHandle(DB_ui_ht, frame, 200+ev)
        if t!=null then
            call FlushChildHashtable(DB_ui_ht, GetHandleId(t))
            call DestroyTrigger(t)
        endif
        set ev=ev+1
    endloop
    call DB_mundo_solta(frame)
    //{{KK_SE:KK_UI_HOVER_SONDA}}
    call DB_sonda_tira(frame)
    //{{KK_FIMSE:KK_UI_HOVER_SONDA}}
    call FlushChildHashtable(DB_ui_ht, frame)
    if DB_mouse_focus==frame then
        set DB_mouse_focus=0
    endif
    call RemoveSavedHandle(DB_frame_ht, frame, 0)
    //{{KK_SE:KK_UI_HOVER_SONDA}}
    call BlzFrameSetVisible(f, false)
    set f=null
    set t=null
    return
    //{{KK_FIMSE:KK_UI_HOVER_SONDA}}
    call DB_cova_poe(f)
    set t=null
endfunction

function DzLoadToc takes string fileName returns nothing
    if fileName==null or fileName=="" then
        return
    endif
    set DB_toc_ok=BlzLoadTOCFile(fileName)
endfunction

location DB_mundo_loc=null
constant integer DB_MUNDO_TT=300
constant integer DB_MUNDO_PAI=301
constant integer DB_MUNDO_FILHO=302
constant real DB_MUNDO_ALTURA=0.022
constant real DB_MUNDO_CAR=14.0

function DB_mundo_largura takes string s returns integer
    local integer n=StringLength(s)
    local integer i=0
    local integer linha=0
    local integer maior=0
    local string c
    loop
        exitwhen i>=n
        set c=SubString(s, i, i+1)
        if c=="|" and i+1<n then
            set c=SubString(s, i+1, i+2)
            if c=="c" or c=="C" then
                set i=i+10
            elseif c=="r" or c=="R" then
                set i=i+2
            elseif c=="n" or c=="N" then
                set linha=0
                set i=i+2
            else
                set linha=linha+1
                set i=i+1
            endif
        elseif c=="\n" then
            set linha=0
            set i=i+1
        else
            set linha=linha+1
            set i=i+1
        endif
        if linha>maior then
            set maior=linha
        endif
    endloop
    return maior
endfunction

function DB_mundo_texto takes integer frame,string s returns nothing
    local texttag tt
    if DB_ui_ht==null then
        return
    endif
    set tt=LoadTextTagHandle(DB_ui_ht, frame, DB_MUNDO_TT)
    if tt==null then
        return
    endif
    if s==null then
        set s=""
    endif
    call SetTextTagText(tt, s, DB_MUNDO_ALTURA)
    call SetTextTagPos(tt, LoadReal(DB_ui_ht, frame, DB_MUNDO_TT+3)-DB_MUNDO_CAR*0.5*I2R(DB_mundo_largura(s)), LoadReal(DB_ui_ht, frame, DB_MUNDO_TT+4), LoadReal(DB_ui_ht, frame, DB_MUNDO_TT+5))
    set tt=null
endfunction

function DB_mundo_prende takes integer frame,real x,real y,real z returns nothing
    local framehandle f=DB_fh(frame)
    local framehandle t
    local texttag tt
    local string s=""
    if f==null then
        return
    endif
    call DB_ui_ht_ok()
    set tt=LoadTextTagHandle(DB_ui_ht, frame, DB_MUNDO_TT)
    if tt==null then
        set tt=CreateTextTag()
        call SaveTextTagHandle(DB_ui_ht, frame, DB_MUNDO_TT, tt)
        call SetTextTagPermanent(tt, true)
        call SetTextTagColor(tt, 255, 255, 255, 255)
        call SetTextTagVisibility(tt, BlzFrameIsVisible(f))
    endif
    if DB_mundo_loc==null then
        set DB_mundo_loc=Location(x, y)
    else
        call MoveLocation(DB_mundo_loc, x, y)
    endif
    call SaveReal(DB_ui_ht, frame, DB_MUNDO_TT+3, x)
    call SaveReal(DB_ui_ht, frame, DB_MUNDO_TT+4, y)
    call SaveReal(DB_ui_ht, frame, DB_MUNDO_TT+5, z-GetLocationZ(DB_mundo_loc))
    set t=DB_fh(LoadInteger(DB_ui_ht, frame, DB_MUNDO_FILHO))
    if t!=null then
        set s=BlzFrameGetText(t)
    endif
    call DB_mundo_texto(frame, s)
    call BlzFrameSetVisible(f, false)
    set tt=null
    set t=null
    set f=null
endfunction

function DB_mundo_solta takes integer frame returns nothing
    local texttag tt
    if DB_ui_ht==null then
        return
    endif
    set tt=LoadTextTagHandle(DB_ui_ht, frame, DB_MUNDO_TT)
    if tt!=null then
        call DestroyTextTag(tt)
        call RemoveSavedHandle(DB_ui_ht, frame, DB_MUNDO_TT)
    endif
    set tt=null
endfunction

function DB_ui_ht_ok takes nothing returns nothing
    if DB_ui_ht==null then
        set DB_ui_ht=InitHashtable()
    endif
endfunction

hashtable DB_dt_ht=InitHashtable()
timer DB_dt_relogio=null
function DB_timer_dt takes nothing returns real
    local timer t=GetExpiredTimer()
    local integer id=GetHandleId(t)
    local real agora
    local real antes
    if t==null then
        return 0.0
    endif
    if DB_dt_relogio!=null then
        set agora=TimerGetElapsed(DB_dt_relogio)
    else
        set agora=TimerGetElapsed(t)
    endif
    set antes=LoadReal(DB_dt_ht, id, 0)
    call SaveReal(DB_dt_ht, id, 0, agora)
    if antes==0.0 then
        return 0.0
    endif
    if agora<=antes or agora-antes>0.5 then
        return 0.0
    endif
    return agora-antes
endfunction

function DB_ui_entra takes nothing returns nothing
    if GetLocalPlayer()==GetTriggerPlayer() then
        set DB_mouse_focus=LoadInteger(DB_ui_ht, GetHandleId(GetTriggeringTrigger()), 0)
    endif
endfunction

function DB_ui_sai takes nothing returns nothing
    if GetLocalPlayer()==GetTriggerPlayer() and DB_mouse_focus==LoadInteger(DB_ui_ht, GetHandleId(GetTriggeringTrigger()), 0) then
        set DB_mouse_focus=0
    endif
endfunction

function DB_ui_foco_liga takes framehandle f,integer id returns nothing
    local trigger t
    if f==null or id==0 then
        return
    endif
    call DB_ui_ht_ok()
    if LoadBoolean(DB_ui_ht, id, 1) then
        return
    endif
    call SaveBoolean(DB_ui_ht, id, 1, true)
    set t=CreateTrigger()
    call BlzTriggerRegisterFrameEvent(t, f, FRAMEEVENT_MOUSE_ENTER)
    call TriggerAddAction(t, function DB_ui_entra)
    call SaveInteger(DB_ui_ht, GetHandleId(t), 0, id)
    call SaveTriggerHandle(DB_ui_ht, id, 200, t)
    set t=CreateTrigger()
    call BlzTriggerRegisterFrameEvent(t, f, FRAMEEVENT_MOUSE_LEAVE)
    call TriggerAddAction(t, function DB_ui_sai)
    call SaveInteger(DB_ui_ht, GetHandleId(t), 0, id)
    call SaveTriggerHandle(DB_ui_ht, id, 201, t)
    set t=null
endfunction

function DB_ui_foco_pedido takes framehandle f,integer id returns nothing
    //{{KK_SE:KK_UI_HOVER_SONDA}}
    if DB_ui_ht!=null and not LoadBoolean(DB_ui_ht, id, DB_UI_CRIADO_TIPO) and not LoadBoolean(DB_ui_ht, id, DB_UI_SD_PODE) then
        call DB_ui_foco_liga(f, id)
    endif
    //{{KK_FIMSE:KK_UI_HOVER_SONDA}}
    return
endfunction

function DB_ui_foco takes framehandle f,integer id returns nothing
    //{{KK_SE:KK_UI_FOCO_PEDIDO}}
    call DB_ui_ht_ok()
    call DB_ui_foco_pedido(f, id)
    return
    //{{KK_FIMSE:KK_UI_FOCO_PEDIDO}}
    call DB_ui_foco_liga(f, id)
endfunction

function DB_ui_foco_fundo takes framehandle f,integer id returns nothing
    //{{KK_SE:KK_UI_FOCO_SO_BOTAO}}
    call DB_ui_ht_ok()
    return
    //{{KK_FIMSE:KK_UI_FOCO_SO_BOTAO}}
    call DB_ui_foco(f, id)
endfunction

function DB_ui_roda takes nothing returns nothing
    set DB_wheel_delta=R2I(BlzGetTriggerFrameValue())
    if DB_roda_trig!=null then
        call TriggerExecute(DB_roda_trig)
    endif
endfunction

//{{KK_SE:KK_UI_RODA_PEDIDA}}
function DB_ui_roda_valor takes nothing returns nothing
    set DB_wheel_delta=R2I(BlzGetTriggerFrameValue())
endfunction

//{{KK_FIMSE:KK_UI_RODA_PEDIDA}}
function DB_ui_roda_registra takes framehandle f,integer id returns nothing
    local trigger t
    //{{KK_SE:KK_UI_RODA_PEDIDA}}
    call DB_ui_ht_ok()
    return
    //{{KK_FIMSE:KK_UI_RODA_PEDIDA}}
    if f==null or id==0 then
        return
    endif
    call DB_ui_ht_ok()
    if HaveSavedHandle(DB_ui_ht, id, 202) then
        return
    endif
    set t=CreateTrigger()
    call BlzTriggerRegisterFrameEvent(t, f, FRAMEEVENT_MOUSE_WHEEL)
    call TriggerAddAction(t, function DB_ui_roda)
    call SaveInteger(DB_ui_ht, GetHandleId(t), 0, id)
    call SaveTriggerHandle(DB_ui_ht, id, 202, t)
    set t=null
endfunction

function DB_ui_relogio_ok takes nothing returns nothing
    if DB_ui_relogio==null then
        set DB_ui_relogio=CreateTimer()
        call TimerStart(DB_ui_relogio, 1000000.0, false, null)
    endif
endfunction

function DB_ui_solta_foco takes nothing returns nothing
    local framehandle f
    call DB_ui_relogio_ok()
    call SaveReal(DB_ui_ht, LoadInteger(DB_ui_ht, GetHandleId(GetTriggeringTrigger()), 0), DB_UI_ECO+GetPlayerId(GetTriggerPlayer()), TimerGetElapsed(DB_ui_relogio))
    if GetLocalPlayer()==GetTriggerPlayer() then
        set f=DB_fh(LoadInteger(DB_ui_ht, GetHandleId(GetTriggeringTrigger()), 0))
        if f!=null then
            call BlzFrameSetEnable(f, false)
            call BlzFrameSetEnable(f, true)
        endif
        set f=null
    endif
endfunction

constant real DB_DUPLO_JANELA=0.45
constant integer DB_UI_DUPLO=400
timer DB_ui_relogio=null
constant integer DB_UI_ECO=430
constant real DB_ECO_JANELA=0.25

function DB_ui_duplo takes nothing returns boolean
    local integer q=LoadInteger(DB_ui_ht, GetHandleId(GetTriggeringTrigger()), 0)
    local integer k=DB_UI_DUPLO+GetPlayerId(GetTriggerPlayer())
    local real agora=TimerGetElapsed(DB_ui_relogio)
    if HaveSavedReal(DB_ui_ht, q, k) and agora-LoadReal(DB_ui_ht, q, k)<=DB_DUPLO_JANELA then
        call RemoveSavedReal(DB_ui_ht, q, k)
        return true
    endif
    call SaveReal(DB_ui_ht, q, k, agora)
    return false
endfunction

function DB_ui_eco takes nothing returns boolean
    local integer q=LoadInteger(DB_ui_ht, GetHandleId(GetTriggeringTrigger()), 0)
    local integer k=DB_UI_ECO+GetPlayerId(GetTriggerPlayer())
    if DB_ui_relogio!=null and HaveSavedReal(DB_ui_ht, q, k) then
        if TimerGetElapsed(DB_ui_relogio)-LoadReal(DB_ui_ht, q, k)<=DB_ECO_JANELA then
            return false
        endif
    endif
    return true
endfunction

//{{KK_SE:KK_UI_ATALHOS}}
//@GLOBALS
hashtable DB_atalho_ht=InitHashtable()
boolean DB_atalho_lido=false
//@ENDGLOBALS
constant integer DB_ATALHO=460
constant real DB_ATALHO_JANELA=0.30

function DB_atalho_tecla_de takes string nome returns integer
    local string lista="{{KK_UI_ATALHOS_LISTA}}"
    local integer n=StringLength(lista)
    local integer i=0
    local integer ini=0
    local integer igual
    local string par
    if not DB_atalho_lido then
        set DB_atalho_lido=true
        loop
            exitwhen i>n
            if i==n or SubString(lista, i, i+1)=="|" then
                if i>ini then
                    set par=SubString(lista, ini, i)
                    set igual=0
                    loop
                        exitwhen igual>=StringLength(par) or SubString(par, igual, igual+1)=="="
                        set igual=igual+1
                    endloop
                    if igual<StringLength(par) then
                        call SaveInteger(DB_atalho_ht, 0, StringHash(SubString(par, 0, igual)), S2I(SubString(par, igual+1, StringLength(par))))
                    endif
                endif
                set ini=i+1
            endif
            set i=i+1
        endloop
    endif
    if nome==null or nome=="" then
        return 0
    endif
    return LoadInteger(DB_atalho_ht, 0, StringHash(nome))
endfunction

function DB_atalho_janela takes integer q,integer p returns boolean
    local real agora
    call DB_ui_relogio_ok()
    set agora=TimerGetElapsed(DB_ui_relogio)
    if HaveSavedReal(DB_ui_ht, q, DB_ATALHO+p) and agora-LoadReal(DB_ui_ht, q, DB_ATALHO+p)<DB_ATALHO_JANELA then
        return false
    endif
    call SaveReal(DB_ui_ht, q, DB_ATALHO+p, agora)
    return true
endfunction

function DB_atalho_cond takes nothing returns boolean
    return DB_atalho_janela(LoadInteger(DB_ui_ht, GetHandleId(GetTriggeringTrigger()), 0), GetPlayerId(GetTriggerPlayer()))
endfunction

function DB_atalho_tecla takes nothing returns nothing
    local integer k=LoadInteger(DB_atalho_ht, GetHandleId(GetTriggeringTrigger()), 0)
    local integer p=GetPlayerId(GetTriggerPlayer())
    local integer n
    local integer j=1
    local integer q
    local trigger t
    if not BlzGetTriggerPlayerIsKeyDown() then
        call SaveBoolean(DB_atalho_ht, k, 100+p, false)
        return
    endif
    if LoadBoolean(DB_atalho_ht, k, 100+p) then
        return
    endif
    call SaveBoolean(DB_atalho_ht, k, 100+p, true)
    set n=LoadInteger(DB_atalho_ht, k, 0)
    loop
        exitwhen j>n
        set q=LoadInteger(DB_atalho_ht, k, j)
        set t=LoadTriggerHandle(DB_ui_ht, q, 101)
        if t==null then
            set t=LoadTriggerHandle(DB_ui_ht, q, 104)
        endif
        if t!=null and DB_atalho_janela(q, p) then
            call TriggerExecute(t)
        endif
        set j=j+1
    endloop
    set t=null
endfunction

function DB_atalho_liga takes framehandle f,integer frame,trigger t returns nothing
    local integer k=DB_atalho_tecla_de(BlzFrameGetName(f))
    local trigger tk
    local integer n
    local integer i=0
    if k<=0 then
        return
    endif
    call TriggerAddCondition(t, Condition(function DB_atalho_cond))
    if LoadBoolean(DB_atalho_ht, frame, k) then
        return
    endif
    call SaveBoolean(DB_atalho_ht, frame, k, true)
    set n=LoadInteger(DB_atalho_ht, k, 0)+1
    call SaveInteger(DB_atalho_ht, k, 0, n)
    call SaveInteger(DB_atalho_ht, k, n, frame)
    if n==1 then
        set tk=CreateTrigger()
        loop
            exitwhen i>=bj_MAX_PLAYERS
            call BlzTriggerRegisterPlayerKeyEvent(tk, Player(i), ConvertOsKeyType(k), 0, true)
            call BlzTriggerRegisterPlayerKeyEvent(tk, Player(i), ConvertOsKeyType(k), 0, false)
            set i=i+1
        endloop
        call SaveInteger(DB_atalho_ht, GetHandleId(tk), 0, k)
        call TriggerAddAction(tk, function DB_atalho_tecla)
        set tk=null
    endif
endfunction

//{{KK_FIMSE:KK_UI_ATALHOS}}
//{{KK_SE:KK_UI_HOVER_SONDA}}
constant integer DB_UI_CRIADO_TIPO=524
constant integer DB_UI_SD_IDX=521
constant integer DB_UI_SD_DICA=522
constant integer DB_UI_SD_AUTOR=523
constant string DB_SONDA_SINC="KK_sd"
constant real DB_SONDA_PERIODO=0.03
constant integer DB_SONDA_ESPERA=3
constant integer DB_SONDA_REPETE=10
constant integer DB_SONDA_TETO=8000
integer array DB_sonda_q
framehandle array DB_sonda_dica
integer DB_sonda_n=0
integer DB_sonda_sobre=0
integer DB_sonda_fora=0
integer DB_sonda_dif=0
integer array DB_sonda_de
timer DB_sonda_tm=null
trigger DB_sonda_t=null

function DB_sonda_passa takes integer p,integer novo returns nothing
    local integer velho=DB_sonda_de[p]
    local trigger t
    if velho==novo then
        return
    endif
    set DB_sonda_de[p]=novo
    if velho!=0 then
        set t=LoadTriggerHandle(DB_ui_ht, velho, 103)
        if t!=null then
            call TriggerExecute(t)
        endif
    endif
    if novo!=0 then
        set t=LoadTriggerHandle(DB_ui_ht, novo, 102)
        if t!=null then
            call TriggerExecute(t)
        endif
    endif
    set t=null
endfunction

function DB_sonda_sinc takes nothing returns nothing
    local string s=BlzGetTriggerSyncData()
    local integer novo=S2I(s)
    if novo==0 and s!="0" then
        return
    endif
    if novo!=0 and LoadInteger(DB_ui_ht, novo, DB_UI_SD_IDX)<=0 then
        return
    endif
    call DB_sonda_passa(GetPlayerId(GetTriggerPlayer()), novo)
endfunction

function DB_sonda_antes_clique takes nothing returns nothing
    local integer q=LoadInteger(DB_ui_ht, GetHandleId(GetTriggeringTrigger()), 0)
    if q!=0 and LoadInteger(DB_ui_ht, q, DB_UI_SD_IDX)>0 then
        call DB_sonda_passa(GetPlayerId(GetTriggerPlayer()), q)
    endif
endfunction

function DB_sonda_local takes integer velho,integer novo returns nothing
    local framehandle d
    if velho!=0 and LoadBoolean(DB_ui_ht, velho, DB_UI_SD_AUTOR) then
        set d=DB_fh(LoadInteger(DB_ui_ht, velho, DB_UI_SD_DICA))
        if d!=null then
            call BlzFrameSetVisible(d, false)
        endif
    endif
    if novo!=0 and LoadBoolean(DB_ui_ht, novo, DB_UI_SD_AUTOR) then
        set d=DB_fh(LoadInteger(DB_ui_ht, novo, DB_UI_SD_DICA))
        if d!=null then
            call BlzFrameSetVisible(d, true)
        endif
    endif
    set d=null
endfunction

function DB_sonda_tique takes nothing returns nothing
    local integer i
    local integer achou=0
    local integer eu
    if DB_sonda_sobre!=0 then
        set i=LoadInteger(DB_ui_ht, DB_sonda_sobre, DB_UI_SD_IDX)
        if i>0 and BlzFrameIsVisible(DB_sonda_dica[i]) then
            set achou=DB_sonda_sobre
        endif
    endif
    if achou==0 then
        set i=DB_sonda_n
        loop
            exitwhen i<1
            if BlzFrameIsVisible(DB_sonda_dica[i]) then
                set achou=DB_sonda_q[i]
                exitwhen true
            endif
            set i=i-1
        endloop
    endif
    if achou==0 and DB_sonda_sobre!=0 then
        set DB_sonda_fora=DB_sonda_fora+1
        if DB_sonda_fora<DB_SONDA_ESPERA then
            return
        endif
    endif
    set DB_sonda_fora=0
    if achou!=DB_sonda_sobre then
        call DB_sonda_local(DB_sonda_sobre, achou)
        set DB_sonda_sobre=achou
        set DB_sonda_dif=0
        call BlzSendSyncData(DB_SONDA_SINC, I2S(achou))
        return
    endif
    set eu=GetPlayerId(GetLocalPlayer())
    if DB_sonda_de[eu]!=DB_sonda_sobre then
        set DB_sonda_dif=DB_sonda_dif+1
        if DB_sonda_dif>=DB_SONDA_REPETE then
            set DB_sonda_dif=0
            call BlzSendSyncData(DB_SONDA_SINC, I2S(DB_sonda_sobre))
        endif
    else
        set DB_sonda_dif=0
    endif
endfunction

function DB_sonda_liga takes nothing returns nothing
    local integer i=0
    if DB_sonda_t!=null then
        return
    endif
    set DB_sonda_t=CreateTrigger()
    loop
        exitwhen i>=bj_MAX_PLAYERS
        call BlzTriggerRegisterPlayerSyncEvent(DB_sonda_t, Player(i), DB_SONDA_SINC, false)
        set i=i+1
    endloop
    call TriggerAddAction(DB_sonda_t, function DB_sonda_sinc)
    set DB_sonda_tm=CreateTimer()
    call TimerStart(DB_sonda_tm, DB_SONDA_PERIODO, true, function DB_sonda_tique)
endfunction

function DB_sonda_poe takes framehandle f,integer frame returns boolean
    local framehandle d
    local framehandle a=null
    local integer dica
    if LoadInteger(DB_ui_ht, frame, DB_UI_SD_IDX)>0 then
        return true
    endif
    if DB_sonda_n>=DB_SONDA_TETO then
        return false
    endif
    call DB_sonda_liga()
    set d=BlzCreateFrameByType("FRAME", "DB_sonda", f, "", 0)
    if d==null then
        return false
    endif
    call BlzFrameSetPoint(d, FRAMEPOINT_BOTTOMLEFT, f, FRAMEPOINT_TOPLEFT, 0.0, 0.002)
    call BlzFrameSetSize(d, 0.001, 0.001)
    set dica=LoadInteger(DB_ui_ht, frame, DB_UI_SD_DICA)
    if dica!=0 then
        set a=DB_fh(dica)
    endif
    if a==null then
        call BlzFrameSetTooltip(f, d)
        call BlzFrameSetVisible(d, false)
    else
        call BlzFrameSetVisible(d, false)
        set d=a
    endif
    set DB_sonda_n=DB_sonda_n+1
    set DB_sonda_q[DB_sonda_n]=frame
    set DB_sonda_dica[DB_sonda_n]=d
    call SaveInteger(DB_ui_ht, frame, DB_UI_SD_IDX, DB_sonda_n)
    set d=null
    set a=null
    return true
endfunction

function DB_sonda_tira takes integer frame returns nothing
    local integer i
    local integer p=0
    if DB_ui_ht==null then
        return
    endif
    set i=LoadInteger(DB_ui_ht, frame, DB_UI_SD_IDX)
    if i<=0 then
        return
    endif
    set DB_sonda_q[i]=DB_sonda_q[DB_sonda_n]
    set DB_sonda_dica[i]=DB_sonda_dica[DB_sonda_n]
    call SaveInteger(DB_ui_ht, DB_sonda_q[i], DB_UI_SD_IDX, i)
    set DB_sonda_q[DB_sonda_n]=0
    set DB_sonda_dica[DB_sonda_n]=null
    set DB_sonda_n=DB_sonda_n-1
    call RemoveSavedInteger(DB_ui_ht, frame, DB_UI_SD_IDX)
    loop
        exitwhen p>=bj_MAX_PLAYERS
        if DB_sonda_de[p]==frame then
            set DB_sonda_de[p]=0
        endif
        set p=p+1
    endloop
    if DB_sonda_sobre==frame then
        set DB_sonda_sobre=0
        set DB_sonda_fora=0
    endif
endfunction

//{{KK_FIMSE:KK_UI_HOVER_SONDA}}
function DzFrameSetScriptByCode takes integer frame,integer eventId,code funcHandle,boolean sync returns nothing
    local framehandle f=DB_fh(frame)
    local frameeventtype ev=DB_ev(eventId)
    local trigger t
    if f==null or ev==null then
        return
    endif
    call DB_ui_ht_ok()
    call DB_ui_foco(f, frame)
    set t=LoadTriggerHandle(DB_ui_ht, frame, 100+eventId)
    if t!=null then
        call FlushChildHashtable(DB_ui_ht, GetHandleId(t))
        call DestroyTrigger(t)
        call RemoveSavedHandle(DB_ui_ht, frame, 100+eventId)
    endif
    if funcHandle==null then
        set t=null
        return
    endif
    //{{KK_SE:KK_UI_HOVER_SONDA}}
    if LoadBoolean(DB_ui_ht, frame, DB_UI_SD_PODE) then
        call DB_sonda_poe(f, frame)
    endif
    //{{KK_FIMSE:KK_UI_HOVER_SONDA}}
    //{{KK_INCLUI:quadro_evento}}
    if eventId==12 or (eventId==4 and LoadBoolean(DB_ui_ht, frame, 2)) then
        set t=CreateTrigger()
        if LoadBoolean(DB_ui_ht, frame, 2) then
            call BlzTriggerRegisterFrameEvent(t, f, FRAMEEVENT_CONTROL_CLICK)
        else
            call BlzTriggerRegisterFrameEvent(t, f, FRAMEEVENT_MOUSE_UP)
        endif
        call SaveInteger(DB_ui_ht, GetHandleId(t), 0, frame)
        //{{KK_SE:KK_UI_HOVER_SONDA}}
        if eventId==4 and LoadBoolean(DB_ui_ht, frame, DB_UI_SD_PODE) then
            call TriggerAddAction(t, function DB_sonda_antes_clique)
        endif
        //{{KK_FIMSE:KK_UI_HOVER_SONDA}}
        if eventId==12 then
            if DB_ui_relogio==null then
                set DB_ui_relogio=CreateTimer()
                call TimerStart(DB_ui_relogio, 1000000.0, false, null)
            endif
            call TriggerAddCondition(t, Condition(function DB_ui_duplo))
        endif
        if LoadBoolean(DB_ui_ht, frame, 2) then
            call TriggerAddAction(t, function DB_ui_solta_foco)
        endif
        call TriggerAddAction(t, funcHandle)
        call SaveTriggerHandle(DB_ui_ht, frame, 100+eventId, t)
        //{{KK_SE:KK_UI_ATALHOS}}
        if eventId==4 then
            call DB_atalho_liga(f, frame, t)
        endif
        //{{KK_FIMSE:KK_UI_ATALHOS}}
        set t=null
        return
    endif
    //{{KK_SE:KK_UI_HOVER_SONDA}}
    if (eventId==2 or eventId==3) and LoadBoolean(DB_ui_ht, frame, DB_UI_SD_PODE) then
        if DB_sonda_poe(f, frame) then
            set t=CreateTrigger()
            call SaveInteger(DB_ui_ht, GetHandleId(t), 0, frame)
            call TriggerAddAction(t, funcHandle)
            call SaveTriggerHandle(DB_ui_ht, frame, 100+eventId, t)
            set t=null
            return
        endif
    endif
    //{{KK_FIMSE:KK_UI_HOVER_SONDA}}
    set t=CreateTrigger()
    call BlzTriggerRegisterFrameEvent(t, f, ev)
    call SaveInteger(DB_ui_ht, GetHandleId(t), 0, frame)
    //{{KK_SE:KK_UI_HOVER_SONDA}}
    if eventId==1 and LoadBoolean(DB_ui_ht, frame, DB_UI_SD_PODE) then
        call TriggerAddAction(t, function DB_sonda_antes_clique)
    endif
    //{{KK_FIMSE:KK_UI_HOVER_SONDA}}
    if eventId==2 and LoadBoolean(DB_ui_ht, frame, 2) then
        call TriggerAddCondition(t, Condition(function DB_ui_eco))
    endif
    if eventId==1 and LoadBoolean(DB_ui_ht, frame, 2) then
        call TriggerAddAction(t, function DB_ui_solta_foco)
    endif
    //{{KK_SE:KK_UI_RODA_PEDIDA}}
    if eventId==6 then
        call TriggerAddAction(t, function DB_ui_roda_valor)
    endif
    //{{KK_FIMSE:KK_UI_RODA_PEDIDA}}
    call TriggerAddAction(t, funcHandle)
    call SaveTriggerHandle(DB_ui_ht, frame, 100+eventId, t)
    //{{KK_SE:KK_UI_ATALHOS}}
    if eventId==1 or eventId==4 then
        call DB_atalho_liga(f, frame, t)
    endif
    //{{KK_FIMSE:KK_UI_ATALHOS}}
    set t=null
endfunction

function DB_quadro_um_aplica takes nothing returns nothing
    set DB_quadro_um_muda=false
    if DB_quadro_um==null then
        return
    endif
    call TriggerClearActions(DB_quadro_um)
    if DB_quadro_um_cod!=null then
        call TriggerAddAction(DB_quadro_um, DB_quadro_um_cod)
    endif
endfunction

function DB_quadro_tique takes nothing returns nothing
    if DB_quadro_trig!=null then
        call TriggerExecute(DB_quadro_trig)
    endif
    if DB_quadro_um_muda then
        call DB_quadro_um_aplica()
    endif
    if DB_quadro_um_cod!=null then
        set DB_quadro_no_tique=true
        call TriggerExecute(DB_quadro_um)
        set DB_quadro_no_tique=false
    endif
endfunction

function DB_quadro_relogio takes nothing returns nothing
    if DB_quadro_timer==null then
        set DB_quadro_timer=CreateTimer()
        call TimerStart(DB_quadro_timer, 0.03, true, function DB_quadro_tique)
    endif
endfunction

function DB_quadro_pode_limpar takes nothing returns boolean
    return GetTriggerPlayer()==null
endfunction

function DzFrameSetUpdateCallbackByCode takes code funcHandle returns nothing
    if funcHandle==null then
        if DB_quadro_pode_limpar() then
            set DB_quadro_um_cod=null
            set DB_quadro_um_muda=true
        endif
        return
    endif
    set DB_quadro_um_cod=funcHandle
    set DB_quadro_um_muda=true
    if DB_quadro_um==null then
        set DB_quadro_um=CreateTrigger()
    endif
    call DB_quadro_relogio()
endfunction

function DB_quadro_registra takes code funcHandle,integer chave returns nothing
    call DB_ui_ht_ok()
    if LoadBoolean(DB_ui_ht, -7, chave) then
        return
    endif
    call SaveBoolean(DB_ui_ht, -7, chave, true)
    if DB_quadro_trig==null then
        set DB_quadro_trig=CreateTrigger()
    endif
    call TriggerAddAction(DB_quadro_trig, funcHandle)
    call DB_quadro_relogio()
endfunction

function DB_mov_registra takes trigger trig returns nothing
    local integer i=0
    //{{KK_SE:KK_UI_MOV_PEDIDO}}
    if trig==DB_mundo_trig then
        return
    endif
    //{{KK_FIMSE:KK_UI_MOV_PEDIDO}}
    loop
        exitwhen i>=bj_MAX_PLAYERS
        call TriggerRegisterPlayerEvent(trig, Player(i), EVENT_PLAYER_MOUSE_MOVE)
        set i=i+1
    endloop
endfunction

//{{KK_SE:KK_UI_BORDAS}}
boolean DB_bordas_zero=false

function DB_bordas_aplica takes nothing returns nothing
    if DB_bordas_zero and DB_fundo_tela!=null then
        call BlzFrameSetSize(DB_fundo_tela, 0.0, 0.0001)
    endif
endfunction

//{{KK_FIMSE:KK_UI_BORDAS}}
//{{KK_SE:KK_UI_NOMES_CTX}}
integer array DB_nmc_id
integer DB_nmc_n=0
hashtable DB_nmc_ht=InitHashtable()

function DB_nomes_ctx takes integer id returns nothing
    if DB_nmc_n>=1024 then
        return
    endif
    if HaveSavedBoolean(DB_nmc_ht, 0, id) then
        return
    endif
    call SaveBoolean(DB_nmc_ht, 0, id, true)
    set DB_nmc_id[DB_nmc_n]=id
    set DB_nmc_n=DB_nmc_n+1
endfunction

function DB_nomes_curinga takes string nome returns nothing
    local integer i=0
    local framehandle f
    loop
        exitwhen i>=DB_nmc_n
        set f=BlzGetFrameByName(nome, DB_nmc_id[i])
        if f!=null then
            call DB_fid(f)
        endif
        set i=i+1
    endloop
    set f=null
endfunction

//{{KK_FIMSE:KK_UI_NOMES_CTX}}
//{{KK_SE:KK_UI_NOMES}}
string array DB_nm_nome
integer array DB_nm_id
integer DB_nm_n=0
timer DB_nm_t=null
boolean DB_nm_armado=false

function DB_nomes_resolve takes nothing returns nothing
    local integer i=0
    local framehandle f
    set DB_nm_armado=false
    loop
        exitwhen i>=DB_nm_n
        //{{KK_FIMSE:KK_UI_NOMES}}
        //{{KK_SE:KK_UI_NOMES_CTX}}
        if DB_nm_id[i]<0 then
            call DB_nomes_curinga(DB_nm_nome[i])
        endif
        //{{KK_FIMSE:KK_UI_NOMES_CTX}}
        //{{KK_SE:KK_UI_NOMES}}
        set f=BlzGetFrameByName(DB_nm_nome[i], DB_nm_id[i])
        if f!=null then
            //{{KK_FIMSE:KK_UI_NOMES}}
            //{{KK_SE:KK_UI_CAIXA_NOMES}}
            if not HaveSavedBoolean(DB_caixa_ht, GetHandleId(f), DB_CAIXA_E) and DB_caixa_nome(DB_nm_nome[i]) then
                call DB_caixa_registra(f)
            endif
            //{{KK_FIMSE:KK_UI_CAIXA_NOMES}}
            //{{KK_SE:KK_UI_NOMES}}
            call DB_fid(f)
        endif
        set i=i+1
    endloop
    set f=null
endfunction

function DB_nomes_arma takes nothing returns nothing
    if DB_nm_armado or DB_nm_t==null or DB_nm_n==0 then
        return
    endif
    set DB_nm_armado=true
    call TimerStart(DB_nm_t, 0.00, false, function DB_nomes_resolve)
endfunction

function DB_nome_pendente takes string nome,integer id returns nothing
    if DB_nm_n<8190 then
        set DB_nm_nome[DB_nm_n]=nome
        set DB_nm_id[DB_nm_n]=id
        set DB_nm_n=DB_nm_n+1
    endif
    call DB_nomes_arma()
endfunction

//{{KK_FIMSE:KK_UI_NOMES}}
function DB_ui_pos_init takes nothing returns nothing
    local integer i=0
    set DB_pos_init=true
    //{{KK_SE:KK_UI_MSG}}
    set DB_msg_console=BlzGetFrameByName("ConsoleUI", 0)
    //{{KK_FIMSE:KK_UI_MSG}}
    call DzGetGameUI()
    call DzFrameGetPortrait()
    call DzFrameGetTooltip()
    loop
        exitwhen i>11
        call DB_origin(ORIGIN_FRAME_COMMAND_BUTTON, i)
        call DB_comando_nome(i)
        set i=i+1
    endloop
    set i=0
    loop
        exitwhen i>6
        call DB_origin(ORIGIN_FRAME_HERO_BUTTON, i)
        set i=i+1
    endloop
    set i=0
    loop
        exitwhen i>5
        call DB_origin(ORIGIN_FRAME_ITEM_BUTTON, i)
        set i=i+1
    endloop
    set DB_fundo_tela=BlzGetFrameByName("ConsoleUIBackdrop", 0)
    //{{KK_SE:KK_UI_FORA}}
    call DB_fora_prepara()
    call DB_fora_heroi_aplica()
    call TimerStart(CreateTimer(), 0.03, true, function DB_fora_tique)
    //{{KK_FIMSE:KK_UI_FORA}}
    //{{KK_SE:KK_UI_COMANDO_ESCALA}}
    call DB_cmd_prepara()
    //{{KK_FIMSE:KK_UI_COMANDO_ESCALA}}
    //{{KK_SE:KK_UI_MINI_TAMANHO}}
    call DB_mt_prepara()
    //{{KK_FIMSE:KK_UI_MINI_TAMANHO}}
    //{{KK_SE:KK_UI_BORDAS}}
    call DB_bordas_aplica()
    //{{KK_FIMSE:KK_UI_BORDAS}}
    //{{KK_SE:KK_TECLAS}}
    call DB_teclas_registra()
    //{{KK_FIMSE:KK_TECLAS}}
    //{{KK_SE:KK_TECLAS_ESC}}
    call DB_esc_registra()
    //{{KK_FIMSE:KK_TECLAS_ESC}}
    call DB_mov_registra(DB_mundo_trig)
    set i=0
    loop
        exitwhen i>=DB_mov_n
        call DB_mov_registra(DB_mov_fila[i])
        set DB_mov_fila[i]=null
        set i=i+1
    endloop
    set DB_mov_n=0
    call DestroyTimer(GetExpiredTimer())
endfunction

function DB_ui_boot takes nothing returns nothing
    local trigger t=CreateTrigger()
    set DB_sel_g=CreateGroup()
    call DB_ui_ht_ok()
    //{{KK_SE:KK_UI_LARGA}}
    if DB_dt_relogio==null then
        set DB_dt_relogio=CreateTimer()
        call TimerStart(DB_dt_relogio, 1000000.0, false, null)
    endif
    //{{KK_FIMSE:KK_UI_LARGA}}
    if DB_fundo_tela==null then
        set DB_fundo_tela=BlzGetFrameByName("ConsoleUIBackdrop", 0)
    endif
    call DB_init_pontos()
    call DB_init_eventos()
    call TriggerAddAction(t, function DB_sv_prepara)
    call TriggerExecute(t)
    call DestroyTrigger(t)
    set t=null
    set DB_mundo_trig=CreateTrigger()
    call TriggerAddAction(DB_mundo_trig, function DB_mouse_mundo)
    call TimerStart(CreateTimer(), 0.00, false, function DB_ui_pos_init)
    set DB_cova_relogio=CreateTimer()
    call TimerStart(DB_cova_relogio, 0.25, true, function DB_cova_passa)
    //{{KK_SE:KK_UI_HOVER_SONDA}}
    call DB_sonda_liga()
    //{{KK_FIMSE:KK_UI_HOVER_SONDA}}
    //{{KK_SE:KK_UI_NOMES}}
    set DB_nm_t=CreateTimer()
    //{{KK_FIMSE:KK_UI_NOMES}}
    //{{KK_SE:KK_UI_LARGA}}
    call DB_larga_boot()
    //{{KK_FIMSE:KK_UI_LARGA}}
    //{{KK_SE:KK_CMD_ATAQUE}}
    call DB_cmd_atk_boot()
    //{{KK_FIMSE:KK_CMD_ATAQUE}}
endfunction

function DB_i32 takes integer n returns integer
    return n
endfunction

function DB_bit takes integer i,integer indice returns integer
    local integer k=0
    if indice<0 or indice>31 then
        return 0
    endif
    if indice==31 then
        if i<0 then
            return 1
        endif
        return 0
    endif
    if i<0 then
        set i=i+2147483647+1
    endif
    loop
        exitwhen k>=indice
        set i=i/2
        set k=k+1
    endloop
    return i-(i/2)*2
endfunction

function DB_bit_op takes integer a,integer b,integer op returns integer
    if op==1 then
        return BlzBitAnd(a, b)
    elseif op==2 then
        return BlzBitOr(a, b)
    endif
    return BlzBitXor(a, b)
endfunction

function DzBitAnd takes integer a,integer b returns integer
    return BlzBitAnd(a, b)
endfunction

function DzBitOr takes integer a,integer b returns integer
    return BlzBitOr(a, b)
endfunction

function DzBitShiftLeft takes integer i,integer bitsToShift returns integer
    local integer resto
    local integer k=0
    set resto=bitsToShift-bitsToShift/32*32
    if resto<0 then
        set resto=resto+32
    endif
    loop
        exitwhen k>=resto
        set i=i*2
        set k=k+1
    endloop
    return i
endfunction

function DzBitGet takes integer i,integer byteIndex returns integer
    return DB_bit(i, byteIndex)
endfunction

function DzBitSet takes integer i,integer byteIndex,integer byteValue returns integer
    local integer quero=0
    if byteIndex<0 or byteIndex>31 then
        return i
    endif
    if byteValue!=0 then
        set quero=1
    endif
    if DB_bit(i, byteIndex)==quero then
        return i
    endif
    return BlzBitXor(i, DzBitShiftLeft(1, byteIndex))
endfunction

function DzGetWindowWidth takes nothing returns integer
    return BlzGetLocalClientWidth()
endfunction

function DzGetWindowHeight takes nothing returns integer
    return BlzGetLocalClientHeight()
endfunction

function DzGetWindowX takes nothing returns integer
    return 0
endfunction

function DzGetWindowY takes nothing returns integer
    return 0
endfunction

//{{KK_SE:KK_UI_MOUSE_POS}}
boolean DB_mouse_virt=false
integer DB_mouse_vx=0
integer DB_mouse_vy=0

function DB_mouse_rx takes nothing returns integer
    local integer w=BlzGetLocalClientWidth()
    if w<=0 then
        return 0
    endif
    return R2I(BlzPixelToFrameX(BlzGetMouseScreenPosX())/0.8*w+0.5)
endfunction

function DB_mouse_ry takes nothing returns integer
    local integer h=BlzGetLocalClientHeight()
    if h<=0 then
        return 0
    endif
    return R2I((1.0-BlzPixelToFrameY(BlzGetMouseScreenPosY())/0.6)*h+0.5)
endfunction

//{{KK_FIMSE:KK_UI_MOUSE_POS}}
function DzGetMouseXRelative takes nothing returns integer
    local integer w=BlzGetLocalClientWidth()
    local real fx=BlzPixelToFrameX(BlzGetMouseScreenPosX())
    //{{KK_SE:KK_UI_MOUSE_POS}}
    if DB_mouse_virt then
        return DB_mouse_vx
    endif
    //{{KK_FIMSE:KK_UI_MOUSE_POS}}
    if w<=0 then
        return 0
    endif
    //{{KK_SE:KK_UI_LARGA}}
    call DB_larga_mede()
    set fx=(fx+DB_larga_dx)/DB_larga_sx
    //{{KK_FIMSE:KK_UI_LARGA}}
    return R2I(fx/0.8*w+0.5)
endfunction

function DzGetMouseYRelative takes nothing returns integer
    local integer h=BlzGetLocalClientHeight()
    local real fy=BlzPixelToFrameY(BlzGetMouseScreenPosY())
    //{{KK_SE:KK_UI_MOUSE_POS}}
    if DB_mouse_virt then
        return DB_mouse_vy
    endif
    //{{KK_FIMSE:KK_UI_MOUSE_POS}}
    if h<=0 then
        return 0
    endif
    return R2I((1.0-fy/0.6)*h+0.5)
endfunction

function DzGetMouseX takes nothing returns integer
    return DzGetMouseXRelative()
endfunction

function DzGetMouseY takes nothing returns integer
    return DzGetMouseYRelative()
endfunction

function DB_mouse_id takes nothing returns integer
    local player p=GetTriggerPlayer()
    local integer i
    if p==null then
        set p=GetLocalPlayer()
    endif
    set i=GetPlayerId(p)
    set p=null
    return i
endfunction

function DzGetMouseTerrainX takes nothing returns real
    return DB_mouse_wx[DB_mouse_id()]
endfunction

function DzGetMouseTerrainY takes nothing returns real
    return DB_mouse_wy[DB_mouse_id()]
endfunction

function DB_mouse_mundo takes nothing returns nothing
    local integer i=GetPlayerId(GetTriggerPlayer())
    set DB_mouse_wx[i]=BlzGetTriggerPlayerMouseX()
    set DB_mouse_wy[i]=BlzGetTriggerPlayerMouseY()
    //{{KK_SE:KK_UI_MOUSE_POS}}
    if GetLocalPlayer()==GetTriggerPlayer() then
        set DB_mouse_virt=false
    endif
    //{{KK_FIMSE:KK_UI_MOUSE_POS}}
endfunction

function DzGetWheelDelta takes nothing returns integer
    return DB_wheel_delta
endfunction

function DzGetMouseFocus takes nothing returns integer
    //{{KK_SE:KK_UI_HOVER_SONDA}}
    if DB_sonda_tm!=null and DB_sonda_sobre!=0 then
        return DB_sonda_sobre
    endif
    //{{KK_FIMSE:KK_UI_HOVER_SONDA}}
    return DB_mouse_focus
endfunction

function DzGetUnitUnderMouse takes nothing returns unit
    return BlzGetMouseFocusUnit()
endfunction

function DzIsWindowActive takes nothing returns boolean
    return BlzIsLocalClientActive()
endfunction

function DzSetMousePos takes integer x,integer y returns nothing
    //{{KK_SE:KK_UI_MOUSE_POS}}
    set x=x-DzGetWindowX()
    set y=y-DzGetWindowY()
    if x==DB_mouse_rx() and y==DB_mouse_ry() then
        set DB_mouse_virt=false
    else
        set DB_mouse_virt=true
        set DB_mouse_vx=x
        set DB_mouse_vy=y
    endif
    //{{KK_FIMSE:KK_UI_MOUSE_POS}}
    //{{KK_SE:KK_UI_LARGA}}
    call DB_larga_mede()
    if BlzGetLocalClientWidth()>0 and x==R2I((BlzPixelToFrameX(BlzGetMouseScreenPosX())+DB_larga_dx)/DB_larga_sx/0.8*BlzGetLocalClientWidth()+0.5) and y==DB_mouse_ry() then
        set DB_mouse_virt=false
    endif
    //{{KK_FIMSE:KK_UI_LARGA}}
endfunction

function DzEnableWideScreen takes boolean enable returns nothing
endfunction

function DzSetCustomFovFix takes real value returns nothing
endfunction

function DzTriggerRegisterKeyEventByCode takes trigger trig,integer key,integer status,boolean sync,code funcHandle returns nothing
    local integer i=0
    local oskeytype k=ConvertOsKeyType(key)
    if trig==null or funcHandle!=null then
        set trig=CreateTrigger()
    endif
    loop
        exitwhen i>=bj_MAX_PLAYERS
        call BlzTriggerRegisterPlayerKeyEvent(trig, Player(i), k, 0, status==1)
        set i=i+1
    endloop
    if funcHandle!=null then
        call TriggerAddAction(trig, funcHandle)
    elseif not sync then
        call TriggerAddCondition(trig, Condition(function DB_cond_local))
    endif
endfunction

function DzTriggerRegisterKeyEvent takes trigger trig,integer key,integer status,boolean sync,string func returns nothing
    call DzTriggerRegisterKeyEventByCode(trig, key, status, sync, null)
endfunction

function DB_ui_cond_botao takes nothing returns boolean
    local integer b=LoadInteger(DB_ui_ht, GetHandleId(GetTriggeringTrigger()), 2)
    if b==0 or b==7 or b<0 or b>7 then
        return true
    endif
    if BlzGetTriggerPlayerMouseButton()==MOUSE_BUTTON_TYPE_LEFT then
        return BlzBitAnd(b, 1)!=0
    elseif BlzGetTriggerPlayerMouseButton()==MOUSE_BUTTON_TYPE_RIGHT then
        return BlzBitAnd(b, 2)!=0
    elseif BlzGetTriggerPlayerMouseButton()==MOUSE_BUTTON_TYPE_MIDDLE then
        return BlzBitAnd(b, 4)!=0
    endif
    return true
endfunction

function DB_ui_cond_mouse takes nothing returns boolean
    local integer tid=GetHandleId(GetTriggeringTrigger())
    if LoadBoolean(DB_ui_ht, tid, 4) and not DB_ui_cond_botao() then
        return false
    endif
    if LoadBoolean(DB_ui_ht, tid, 5) and not DB_cond_local() then
        return false
    endif
    return true
endfunction

function DzTriggerRegisterMouseEventByCode takes trigger trig,integer btn,integer status,boolean sync,code funcHandle returns nothing
    local playerevent ev=EVENT_PLAYER_MOUSE_UP
    local integer i=0
    local integer tid
    local integer st=2
    local integer b
    if trig==null or funcHandle!=null then
        set trig=CreateTrigger()
    endif
    call DB_ui_ht_ok()
    if status==1 then
        set ev=EVENT_PLAYER_MOUSE_DOWN
        set st=1
    endif
    set tid=GetHandleId(trig)
    if BlzBitAnd(LoadInteger(DB_ui_ht, tid, 3), st)==0 then
        loop
            exitwhen i>=bj_MAX_PLAYERS
            call TriggerRegisterPlayerEvent(trig, Player(i), ev)
            set i=i+1
        endloop
        call SaveInteger(DB_ui_ht, tid, 3, BlzBitOr(LoadInteger(DB_ui_ht, tid, 3), st))
    endif
    set b=LoadInteger(DB_ui_ht, tid, 2)
    if btn==0 or btn==7 or btn<0 or btn>7 then
        set b=7
    else
        set b=BlzBitOr(b, btn)
    endif
    call SaveInteger(DB_ui_ht, tid, 2, b)
    if not LoadBoolean(DB_ui_ht, tid, 4) then
        call SaveBoolean(DB_ui_ht, tid, 4, true)
        call TriggerAddCondition(trig, Condition(function DB_ui_cond_botao))
    endif
    if funcHandle!=null then
        call TriggerAddAction(trig, funcHandle)
    elseif not sync then
        if not LoadBoolean(DB_ui_ht, tid, 5) then
            call SaveBoolean(DB_ui_ht, tid, 5, true)
            call TriggerAddCondition(trig, Condition(function DB_cond_local))
        endif
    endif
endfunction

function DzTriggerRegisterMouseEvent takes trigger trig,integer btn,integer status,boolean sync,string func returns nothing
    call DzTriggerRegisterMouseEventByCode(trig, btn, status, sync, null)
endfunction

function DzTriggerRegisterMouseMoveEventByCode takes trigger trig,boolean sync,code funcHandle returns nothing
    if trig==null or funcHandle!=null then
        set trig=CreateTrigger()
    endif
    if funcHandle!=null then
        call TriggerAddAction(trig, funcHandle)
    elseif not sync then
        call TriggerAddCondition(trig, Condition(function DB_cond_local))
    endif
    if DB_pos_init then
        call DB_mov_registra(trig)
    else
        set DB_mov_fila[DB_mov_n]=trig
        set DB_mov_n=DB_mov_n+1
    endif
endfunction

function DzTriggerRegisterMouseMoveEvent takes trigger trig,boolean sync,string func returns nothing
    call DzTriggerRegisterMouseMoveEventByCode(trig, sync, null)
endfunction

function DzTriggerRegisterMouseWheelEventByCode takes trigger trig,boolean sync,code funcHandle returns nothing
    if funcHandle==null then
        return
    endif
    if DB_roda_trig==null then
        set DB_roda_trig=CreateTrigger()
    endif
    call TriggerAddAction(DB_roda_trig, funcHandle)
endfunction

function DzTriggerRegisterMouseWheelEvent takes trigger trig,boolean sync,string func returns nothing
    call DzTriggerRegisterMouseWheelEventByCode(trig, sync, null)
endfunction

function DzTriggerRegisterWindowResizeEvent takes trigger trig,boolean sync,string func returns nothing
endfunction

function DzTriggerRegisterWindowResizeEventByCode takes trigger trig,boolean sync,code funcHandle returns nothing
endfunction

function DzIsKeyDown takes integer iKey returns boolean
    if BlzGetTriggerPlayerKey()!=null and GetHandleId(BlzGetTriggerPlayerKey())==iKey then
        return BlzGetTriggerPlayerIsKeyDown()
    endif
    if iKey<0 or iKey>255 then
        return false
    endif
    return DB_key_down[GetPlayerId(GetLocalPlayer())*256+iKey]
endfunction

//{{KK_SE:KK_TECLAS}}
constant string DB_teclas_lista="{{KK_TECLAS_LISTA}}"

function DB_tecla_muda takes nothing returns nothing
    local integer k=GetHandleId(BlzGetTriggerPlayerKey())
    local integer b=GetPlayerId(GetTriggerPlayer())*256
    local integer g
    if k>=0 and k<256 then
        set DB_key_down[b+k]=BlzGetTriggerPlayerIsKeyDown()
        if k>=160 and k<=165 then
            set g=160+((k-160)/2)*2
            set DB_key_down[b+16+(k-160)/2]=DB_key_down[b+g] or DB_key_down[b+g+1]
        endif
    endif
endfunction

function DB_tecla_evento takes trigger t,player p,integer k returns nothing
    local integer m=0
    loop
        exitwhen m>15
        call BlzTriggerRegisterPlayerKeyEvent(t, p, ConvertOsKeyType(k), m, true)
        call BlzTriggerRegisterPlayerKeyEvent(t, p, ConvertOsKeyType(k), m, false)
        set m=m+1
    endloop
endfunction

function DB_botao_muda takes nothing returns nothing
    local integer k=1
    if BlzGetTriggerPlayerMouseButton()==MOUSE_BUTTON_TYPE_RIGHT then
        set k=2
    elseif BlzGetTriggerPlayerMouseButton()==MOUSE_BUTTON_TYPE_MIDDLE then
        set k=4
    endif
    set DB_key_down[GetPlayerId(GetTriggerPlayer())*256+k]=GetTriggerEventId()==EVENT_PLAYER_MOUSE_DOWN
endfunction

function DB_teclas_registra takes nothing returns nothing
    local trigger t=CreateTrigger()
    local trigger tb=null
    local integer i=0
    local integer j
    local integer p
    local integer n=StringLength(DB_teclas_lista)
    local integer k
    call TriggerAddAction(t, function DB_tecla_muda)
    loop
        exitwhen i>=n
        set j=i
        loop
            exitwhen j>=n or SubString(DB_teclas_lista, j, j+1)==","
            set j=j+1
        endloop
        set k=S2I(SubString(DB_teclas_lista, i, j))
        set p=0
        loop
            exitwhen p>=bj_MAX_PLAYERS
            if GetPlayerController(Player(p))==MAP_CONTROL_USER and GetPlayerSlotState(Player(p))==PLAYER_SLOT_STATE_PLAYING then
                if k==1 or k==2 or k==4 then
                    if tb==null then
                        set tb=CreateTrigger()
                        call TriggerAddAction(tb, function DB_botao_muda)
                    endif
                    call TriggerRegisterPlayerEvent(tb, Player(p), EVENT_PLAYER_MOUSE_DOWN)
                    call TriggerRegisterPlayerEvent(tb, Player(p), EVENT_PLAYER_MOUSE_UP)
                elseif k>0 and k<256 then
                    call DB_tecla_evento(t, Player(p), k)
                    if k>=16 and k<=18 then
                        call DB_tecla_evento(t, Player(p), 160+(k-16)*2)
                        call DB_tecla_evento(t, Player(p), 161+(k-16)*2)
                    endif
                endif
            endif
            set p=p+1
        endloop
        set i=j+1
    endloop
    set t=null
    set tb=null
endfunction

//{{KK_FIMSE:KK_TECLAS}}

//{{KK_SE:KK_TECLAS_ESC}}
function DB_esc_solta takes nothing returns nothing
    local integer p=0
    loop
        exitwhen p>=bj_MAX_PLAYERS
        set DB_key_down[p*256+27]=false
        set p=p+1
    endloop
endfunction

function DB_esc_cinematica takes nothing returns nothing
    set DB_key_down[GetPlayerId(GetTriggerPlayer())*256+27]=true
    call TimerStart(DB_esc_relogio, 0.12, false, function DB_esc_solta)
endfunction

function DB_esc_registra takes nothing returns nothing
    local trigger t=CreateTrigger()
    local integer p=0
    set DB_esc_relogio=CreateTimer()
    call TriggerAddAction(t, function DB_esc_cinematica)
    loop
        exitwhen p>=bj_MAX_PLAYERS
        if GetPlayerController(Player(p))==MAP_CONTROL_USER and GetPlayerSlotState(Player(p))==PLAYER_SLOT_STATE_PLAYING then
            call TriggerRegisterPlayerEvent(t, Player(p), EVENT_PLAYER_END_CINEMATIC)
        endif
        set p=p+1
    endloop
    set t=null
endfunction
//{{KK_FIMSE:KK_TECLAS_ESC}}

function DzGetTriggerKey takes nothing returns integer
    return GetHandleId(BlzGetTriggerPlayerKey())
endfunction

function DzGetTriggerKeyPlayer takes nothing returns player
    return GetTriggerPlayer()
endfunction

function DzGetTriggerUIEventPlayer takes nothing returns player
    if DB_quadro_no_tique and GetTriggerPlayer()==null then
        return GetLocalPlayer()
    endif
    return GetTriggerPlayer()
endfunction

function DzGetTriggerUIEventFrame takes nothing returns integer
    local integer id=LoadInteger(DB_ui_ht, GetHandleId(GetTriggeringTrigger()), 0)
    if id!=0 then
        return id
    endif
    return DB_fid(BlzGetTriggerFrame())
endfunction

//{{KK_SE:KK_SYNC_FATIA}}
constant string DB_SF_PREFIXO="kkSF"
hashtable DB_sf_ht=null
trigger DB_sf_trig=null
boolean DB_sf_desp=false
string DB_sf_dado=""
player DB_sf_jog=null
string array DB_sf_resto
integer array DB_sf_prox

function DB_sf_barra takes string s,integer ini returns integer
    local integer n=StringLength(s)
    local integer i=ini
    loop
        exitwhen i>=n
        if SubString(s, i, i+1)=="|" then
            return i
        endif
        set i=i+1
    endloop
    return -1
endfunction

function DB_sf_despacha takes player p,string prefix,string dado returns nothing
    local integer k=StringHash(prefix)
    local integer n=LoadInteger(DB_sf_ht, k, -1)
    local integer i=0
    local trigger t
    local boolean desp0=DB_sf_desp
    local string dado0=DB_sf_dado
    local player jog0=DB_sf_jog
    set DB_sf_desp=true
    set DB_sf_dado=dado
    set DB_sf_jog=p
    loop
        exitwhen i>=n
        if LoadStr(DB_sf_ht, k, -2-i)==prefix then
            set t=LoadTriggerHandle(DB_sf_ht, k, i)
            if t!=null and IsTriggerEnabled(t) then
                if TriggerEvaluate(t) then
                    call TriggerExecute(t)
                endif
            endif
        endif
        set i=i+1
    endloop
    set DB_sf_desp=desp0
    set DB_sf_dado=dado0
    set DB_sf_jog=jog0
    set t=null
    set jog0=null
endfunction

function DB_sf_recebe takes nothing returns nothing
    local string s=BlzGetTriggerSyncData()
    local player p=GetTriggerPlayer()
    local integer id=GetPlayerId(p)
    local integer a
    local integer b=-1
    local integer c=-1
    local integer i
    local integer n
    local integer tam
    local string prefix
    if s==null then
        set p=null
        return
    endif
    set a=DB_sf_barra(s, 0)
    if a>0 then
        set b=DB_sf_barra(s, a+1)
    endif
    if b>a+1 then
        set c=DB_sf_barra(s, b+1)
    endif
    if c<=b+1 then
        set p=null
        return
    endif
    set i=S2I(SubString(s, 0, a))
    set n=S2I(SubString(s, a+1, b))
    set tam=S2I(SubString(s, b+1, c))
    set prefix=SubString(s, c+1, c+1+tam)
    if i==0 then
        set DB_sf_resto[id]=""
        set DB_sf_prox[id]=0
    endif
    if i!=DB_sf_prox[id] or n<1 then
        set DB_sf_resto[id]=""
        set DB_sf_prox[id]=-1
        set p=null
        return
    endif
    set DB_sf_resto[id]=DB_sf_resto[id]+SubString(s, c+1+tam, StringLength(s))
    set DB_sf_prox[id]=i+1
    if i>=n-1 then
        set s=DB_sf_resto[id]
        set DB_sf_resto[id]=""
        set DB_sf_prox[id]=0
        call DB_sf_despacha(p, prefix, s)
    endif
    set p=null
endfunction

function DB_sf_guarda takes trigger trig,string prefix returns nothing
    local integer k=StringHash(prefix)
    local integer n
    local integer i=0
    if DB_sf_ht==null then
        set DB_sf_ht=InitHashtable()
        set DB_sf_trig=CreateTrigger()
        loop
            exitwhen i>=bj_MAX_PLAYERS
            call BlzTriggerRegisterPlayerSyncEvent(DB_sf_trig, Player(i), DB_SF_PREFIXO, false)
            set i=i+1
        endloop
        call TriggerAddAction(DB_sf_trig, function DB_sf_recebe)
    endif
    set n=LoadInteger(DB_sf_ht, k, -1)
    call SaveTriggerHandle(DB_sf_ht, k, n, trig)
    call SaveStr(DB_sf_ht, k, -2-n, prefix)
    call SaveInteger(DB_sf_ht, k, -1, n+1)
endfunction

function DB_sf_envia takes string prefix,string data returns nothing
    local integer n=StringLength(data)
    local integer tam=StringLength(prefix)
    local integer pedaco=DB_SYNC_TRECHO
    local integer partes
    local integer i=0
    local string cab
    if 12+tam+pedaco>DB_SYNC_DIRETO then
        set pedaco=DB_SYNC_DIRETO-12-tam
        if pedaco<16 then
            set pedaco=16
        endif
    endif
    set partes=(n+pedaco-1)/pedaco
    set cab="|"+I2S(partes)+"|"+I2S(tam)+"|"+prefix
    loop
        exitwhen i>=partes
        call BlzSendSyncData(DB_SF_PREFIXO, I2S(i)+cab+SubString(data, i*pedaco, (i+1)*pedaco))
        set i=i+1
    endloop
endfunction

//{{KK_FIMSE:KK_SYNC_FATIA}}
//{{KK_SE:KK_SYNC_RITMO}}
constant string DB_SR_PREFIXO="kkSR"
constant integer DB_SR_POR_TIQUE=4
constant real DB_SR_TIQUE=0.05
constant integer DB_SR_TETO=8000
timer DB_sr_tm=null
trigger DB_sr_trig=null
string array DB_sr_pre
string array DB_sr_dado
boolean array DB_sr_cru
integer DB_sr_ini=0
integer DB_sr_fim=0

function DB_sr_reg takes string prefix,string data returns string
    return I2S(StringLength(prefix))+"|"+prefix+I2S(StringLength(data))+"|"+data
endfunction

function DB_sr_poe1 takes string prefix,string data,boolean cru returns nothing
    set DB_sr_pre[DB_sr_fim]=prefix
    set DB_sr_dado[DB_sr_fim]=data
    set DB_sr_cru[DB_sr_fim]=cru
    set DB_sr_fim=DB_sr_fim+1
endfunction

function DB_sr_poe takes string prefix,string data returns boolean
    local integer n=StringLength(data)
    local integer tam=StringLength(prefix)
    local integer pedaco=DB_SYNC_TRECHO
    local integer partes
    local integer i=0
    local string cab
    if StringLength(DB_sr_reg(prefix, data))<=DB_SYNC_DIRETO then
        if DB_sr_fim>=DB_SR_TETO then
            return false
        endif
        call DB_sr_poe1(prefix, data, false)
        return true
    endif
    if 12+tam+pedaco>DB_SYNC_DIRETO then
        set pedaco=DB_SYNC_DIRETO-12-tam
        if pedaco<16 then
            set pedaco=16
        endif
    endif
    set partes=(n+pedaco-1)/pedaco
    if DB_sr_fim+partes>DB_SR_TETO then
        return false
    endif
    set cab="|"+I2S(partes)+"|"+I2S(tam)+"|"+prefix
    loop
        exitwhen i>=partes
        call DB_sr_poe1(DB_SF_PREFIXO, I2S(i)+cab+SubString(data, i*pedaco, (i+1)*pedaco), true)
        set i=i+1
    endloop
    return true
endfunction

function DB_sr_tique takes nothing returns nothing
    local integer k=0
    local string pacote
    local string r
    loop
        exitwhen k>=DB_SR_POR_TIQUE or DB_sr_ini>=DB_sr_fim
        if DB_sr_cru[DB_sr_ini] then
            call BlzSendSyncData(DB_sr_pre[DB_sr_ini], DB_sr_dado[DB_sr_ini])
            set DB_sr_ini=DB_sr_ini+1
        else
            set pacote=""
            loop
                exitwhen DB_sr_ini>=DB_sr_fim
                exitwhen DB_sr_cru[DB_sr_ini]
                set r=DB_sr_reg(DB_sr_pre[DB_sr_ini], DB_sr_dado[DB_sr_ini])
                exitwhen pacote!="" and StringLength(pacote)+StringLength(r)>DB_SYNC_DIRETO
                set pacote=pacote+r
                set DB_sr_ini=DB_sr_ini+1
            endloop
            call BlzSendSyncData(DB_SR_PREFIXO, pacote)
        endif
        set k=k+1
    endloop
    if DB_sr_ini>=DB_sr_fim then
        set DB_sr_ini=0
        set DB_sr_fim=0
    endif
endfunction

function DB_sr_recebe takes nothing returns nothing
    local string s=BlzGetTriggerSyncData()
    local player p=GetTriggerPlayer()
    local integer n
    local integer i=0
    local integer a
    local integer t
    local string prefix
    if s==null then
        set p=null
        return
    endif
    set n=StringLength(s)
    loop
        exitwhen i>=n
        set a=DB_sf_barra(s, i)
        exitwhen a<=i
        set t=S2I(SubString(s, i, a))
        set prefix=SubString(s, a+1, a+1+t)
        set i=a+1+t
        set a=DB_sf_barra(s, i)
        exitwhen a<=i
        set t=S2I(SubString(s, i, a))
        call DB_sf_despacha(p, prefix, SubString(s, a+1, a+1+t))
        set i=a+1+t
    endloop
    set p=null
endfunction

function DB_sr_guarda takes nothing returns nothing
    local integer i=0
    if DB_sr_tm!=null then
        return
    endif
    set DB_sr_trig=CreateTrigger()
    loop
        exitwhen i>=bj_MAX_PLAYERS
        call BlzTriggerRegisterPlayerSyncEvent(DB_sr_trig, Player(i), DB_SR_PREFIXO, false)
        set i=i+1
    endloop
    call TriggerAddAction(DB_sr_trig, function DB_sr_recebe)
    set DB_sr_tm=CreateTimer()
    call TimerStart(DB_sr_tm, DB_SR_TIQUE, true, function DB_sr_tique)
endfunction

//{{KK_FIMSE:KK_SYNC_RITMO}}
function DzTriggerRegisterSyncData takes trigger trig,string prefix,boolean server returns nothing
    local integer i=0
    if trig==null or prefix==null then
        return
    endif
    loop
        exitwhen i>=bj_MAX_PLAYERS
        call BlzTriggerRegisterPlayerSyncEvent(trig, Player(i), prefix, false)
        set i=i+1
    endloop
    //{{KK_SE:KK_SYNC_FATIA}}
    call DB_sf_guarda(trig, prefix)
    //{{KK_FIMSE:KK_SYNC_FATIA}}
    //{{KK_SE:KK_SYNC_RITMO}}
    call DB_sr_guarda()
    //{{KK_FIMSE:KK_SYNC_RITMO}}
endfunction

function DzSyncData takes string prefix,string data returns nothing
    if prefix==null then
        return
    endif
    if data==null then
        set data=""
    endif
    //{{KK_SE:KK_SYNC_RITMO}}
    if DB_sr_tm!=null then
        if DB_sr_poe(prefix, data) then
            return
        endif
    endif
    //{{KK_FIMSE:KK_SYNC_RITMO}}
    //{{KK_SE:KK_SYNC_FATIA}}
    if StringLength(data)>DB_SYNC_DIRETO then
        call DB_sf_envia(prefix, data)
        return
    endif
    //{{KK_FIMSE:KK_SYNC_FATIA}}
    //{{KK_SE:KK_SYNC_VAZIO}}
    if data=="" then
        set data="~KKvazio~"
    endif
    //{{KK_FIMSE:KK_SYNC_VAZIO}}
    call BlzSendSyncData(prefix, data)
endfunction

function DzSyncDataImmediately takes string prefix,string data returns nothing
    call DzSyncData(prefix, data)
endfunction

function DzGetTriggerSyncData takes nothing returns string
    local string r=BlzGetTriggerSyncData()
    //{{KK_SE:KK_SYNC_FATIA}}
    if DB_sf_desp then
        return DB_sf_dado
    endif
    //{{KK_FIMSE:KK_SYNC_FATIA}}
    if r==null then
        return ""
    endif
    //{{KK_SE:KK_SYNC_VAZIO}}
    if r=="~KKvazio~" then
        return ""
    endif
    //{{KK_FIMSE:KK_SYNC_VAZIO}}
    return r
endfunction

function DzGetTriggerSyncPlayer takes nothing returns player
    //{{KK_SE:KK_SYNC_FATIA}}
    if DB_sf_desp then
        return DB_sf_jog
    endif
    //{{KK_FIMSE:KK_SYNC_FATIA}}
    return GetTriggerPlayer()
endfunction

function EXSetEventDamage takes real amount returns boolean
    call BlzSetEventDamage(amount)
    return true
endfunction

function EXSetUnitFacing takes unit u,real angle returns nothing
    if u==null then
        return
    endif
    call BlzSetUnitFacingEx(u, angle)
endfunction

function EXGetUnitAbility takes unit u,integer abilcode returns ability
    local ability a
    if u==null then
        return null
    endif
    set a=BlzGetUnitAbility(u, abilcode)
    if a!=null then
        call DB_exab_garante()
        call SaveUnitHandle(DB_exab_ht,GetHandleId(a),0,u)
        call SaveInteger(DB_exab_ht,GetHandleId(a),1,abilcode)
    endif
    return a
endfunction

hashtable DB_pausa_ht=null

function EXPauseUnit takes unit u,boolean flag returns nothing
    local integer h
    local integer t
    if u==null then
        return
    endif
    if DB_pausa_ht==null then
        set DB_pausa_ht=InitHashtable()
    endif
    set h=GetHandleId(u)
    set t=GetUnitTypeId(u)
    if flag then
        if HaveSavedInteger(DB_pausa_ht,h,0) and LoadInteger(DB_pausa_ht,h,0)==t then
            return
        endif
        call SaveInteger(DB_pausa_ht,h,0,t)
        call BlzPauseUnitEx(u, true)
    else
        if HaveSavedInteger(DB_pausa_ht,h,0) then
            if LoadInteger(DB_pausa_ht,h,0)==t then
                call BlzPauseUnitEx(u, false)
            endif
            call RemoveSavedInteger(DB_pausa_ht,h,0)
        endif
    endif
endfunction

function EXSetUnitCollisionType takes boolean enable,unit u,integer t returns nothing
    if u==null then
        return
    endif
    call SetUnitPathing(u, enable)
endfunction

hashtable DB_mov_ht=InitHashtable()

function DB_movetype_indice takes integer t returns integer
    if t==0x02 then
        return 0
    elseif t==0x08 then
        return 1
    elseif t==0x04 then
        return 2
    elseif t==0x10 then
        return 3
    elseif t==0x20 then
        return 4
    elseif t==0x40 then
        return 5
    endif
    return -1
endfunction

function DB_mov_aplica takes unit u returns nothing
    if u==null then
        return
    endif
    if HaveSavedBoolean(DB_mov_ht,GetHandleId(u),0) then
        call SetUnitPropWindow(u,0.0)
    endif
endfunction

function EXSetUnitMoveType takes unit u,integer t returns nothing
    local integer i
    if u==null then
        return
    endif
    if t==0x00 or t==0x01 then
        call SaveBoolean(DB_mov_ht,GetHandleId(u),0,true)
        call SetUnitPropWindow(u,0.0)
        return
    endif
    set i=DB_movetype_indice(t)
    if i>=0 then
        if HaveSavedBoolean(DB_mov_ht,GetHandleId(u),0) then
            call RemoveSavedBoolean(DB_mov_ht,GetHandleId(u),0)
            call SetUnitPropWindow(u,GetUnitDefaultPropWindow(u))
        endif
        call BlzSetUnitIntegerField(u, UNIT_IF_MOVE_TYPE, i)
    endif
endfunction

hashtable DB_exab_ht=null
hashtable DB_exit_ht=null
trigger DB_ex_cd_t=null

function DB_ex_cd_cast takes nothing returns nothing
    local unit u=GetSpellAbilityUnit()
    local integer aid=GetSpellAbilityId()
    local integer h
    local integer lv
    local integer lv1
    local real dur
    local real total
    if DB_exab_ht==null or DB_ui_relogio==null or u==null or aid==0 then
        set u=null
        return
    endif
    set h=-GetHandleId(u)
    set lv=GetUnitAbilityLevel(u, aid)-1
    if lv<0 then
        set lv=0
    endif
    set total=BlzGetUnitAbilityCooldown(u, aid, lv)
    if total<=0.0 then
        set total=BlzGetAbilityCooldown(aid, lv)
    endif
    if total<=0.0 then
        set lv1=GetUnitAbilityLevel(u, aid)
        if lv1<1 then
            set lv1=1
        endif
        set total=BlzGetAbilityCooldown(aid, lv1)
        if total<=0.0 then
            set total=BlzGetUnitAbilityCooldown(u, aid, lv1)
        endif
    endif
    set dur=BlzGetUnitAbilityCooldownRemaining(u, aid)
    if dur<=0.0 then
        set dur=total
    endif
    if dur>0.0 then
        call SaveReal(DB_exab_ht, h, aid, TimerGetElapsed(DB_ui_relogio)+dur)
    else
        call RemoveSavedReal(DB_exab_ht, h, aid)
    endif
    set u=null
endfunction

function DB_ex_cd_liga takes nothing returns nothing
    local integer i=0
    if DB_ex_cd_t!=null then
        return
    endif
    set DB_ex_cd_t=CreateTrigger()
    loop
        exitwhen i>=bj_MAX_PLAYER_SLOTS
        call TriggerRegisterPlayerUnitEvent(DB_ex_cd_t, Player(i), EVENT_PLAYER_UNIT_SPELL_EFFECT, null)
        set i=i+1
    endloop
    call TriggerAddAction(DB_ex_cd_t, function DB_ex_cd_cast)
endfunction

function DB_ex_cd_resta takes unit u,integer id returns real
    local integer h
    local real prazo
    local real agora
    if u==null or id==0 or DB_exab_ht==null or DB_ui_relogio==null then
        return 0.0
    endif
    set h=-GetHandleId(u)
    if not HaveSavedReal(DB_exab_ht, h, id) then
        return 0.0
    endif
    set prazo=LoadReal(DB_exab_ht, h, id)
    set agora=TimerGetElapsed(DB_ui_relogio)
    if prazo<=agora then
        call RemoveSavedReal(DB_exab_ht, h, id)
        return 0.0
    endif
    return prazo-agora
endfunction

function DB_exab_garante takes nothing returns nothing
    if DB_exab_ht==null then
        set DB_exab_ht=InitHashtable()
        //{{KK_SE:KK_EX_CD}}
        call DB_ui_relogio_ok()
        call DB_ex_cd_liga()
        //{{KK_FIMSE:KK_EX_CD}}
    endif
endfunction

function DB_exit_garante takes nothing returns nothing
    if DB_exit_ht==null then
        set DB_exit_ht=InitHashtable()
    endif
endfunction

function DB_ex_abil_id takes ability abil returns integer
    local integer id
    if abil==null then
        return 0
    endif
    call DB_exab_garante()
    if HaveSavedInteger(DB_exab_ht,GetHandleId(abil),1) then
        set id=LoadInteger(DB_exab_ht,GetHandleId(abil),1)
        if id!=0 then
            return id
        endif
    endif
    return BlzGetAbilityId(abil)
endfunction

function DB_ex_abil_dono takes ability abil returns unit
    if abil==null then
        return null
    endif
    call DB_exab_garante()
    if not HaveSavedHandle(DB_exab_ht,GetHandleId(abil),0) then
        return null
    endif
    return LoadUnitHandle(DB_exab_ht,GetHandleId(abil),0)
endfunction

function DB_ex_dano_int takes damagetype t returns integer
    if t==DAMAGE_TYPE_UNKNOWN then
        return 0
    elseif t==DAMAGE_TYPE_NORMAL then
        return 4
    elseif t==DAMAGE_TYPE_ENHANCED then
        return 5
    elseif t==DAMAGE_TYPE_FIRE then
        return 8
    elseif t==DAMAGE_TYPE_COLD then
        return 9
    elseif t==DAMAGE_TYPE_LIGHTNING then
        return 10
    elseif t==DAMAGE_TYPE_POISON then
        return 11
    elseif t==DAMAGE_TYPE_DISEASE then
        return 12
    elseif t==DAMAGE_TYPE_DIVINE then
        return 13
    elseif t==DAMAGE_TYPE_MAGIC then
        return 14
    elseif t==DAMAGE_TYPE_SONIC then
        return 15
    elseif t==DAMAGE_TYPE_ACID then
        return 16
    elseif t==DAMAGE_TYPE_FORCE then
        return 17
    elseif t==DAMAGE_TYPE_DEATH then
        return 18
    elseif t==DAMAGE_TYPE_MIND then
        return 19
    elseif t==DAMAGE_TYPE_PLANT then
        return 20
    elseif t==DAMAGE_TYPE_DEFENSIVE then
        return 21
    elseif t==DAMAGE_TYPE_DEMOLITION then
        return 22
    elseif t==DAMAGE_TYPE_SLOW_POISON then
        return 23
    elseif t==DAMAGE_TYPE_SPIRIT_LINK then
        return 24
    elseif t==DAMAGE_TYPE_SHADOW_STRIKE then
        return 25
    elseif t==DAMAGE_TYPE_UNIVERSAL then
        return 26
    endif
    return -1
endfunction

function DB_ex_arma_int takes weapontype t returns integer
    if t==WEAPON_TYPE_WHOKNOWS then
        return 0
    elseif t==WEAPON_TYPE_METAL_LIGHT_CHOP then
        return 1
    elseif t==WEAPON_TYPE_METAL_MEDIUM_CHOP then
        return 2
    elseif t==WEAPON_TYPE_METAL_HEAVY_CHOP then
        return 3
    elseif t==WEAPON_TYPE_METAL_LIGHT_SLICE then
        return 4
    elseif t==WEAPON_TYPE_METAL_MEDIUM_SLICE then
        return 5
    elseif t==WEAPON_TYPE_METAL_HEAVY_SLICE then
        return 6
    elseif t==WEAPON_TYPE_METAL_MEDIUM_BASH then
        return 7
    elseif t==WEAPON_TYPE_METAL_HEAVY_BASH then
        return 8
    elseif t==WEAPON_TYPE_METAL_MEDIUM_STAB then
        return 9
    elseif t==WEAPON_TYPE_METAL_HEAVY_STAB then
        return 10
    elseif t==WEAPON_TYPE_WOOD_LIGHT_SLICE then
        return 11
    elseif t==WEAPON_TYPE_WOOD_MEDIUM_SLICE then
        return 12
    elseif t==WEAPON_TYPE_WOOD_HEAVY_SLICE then
        return 13
    elseif t==WEAPON_TYPE_WOOD_LIGHT_BASH then
        return 14
    elseif t==WEAPON_TYPE_WOOD_MEDIUM_BASH then
        return 15
    elseif t==WEAPON_TYPE_WOOD_HEAVY_BASH then
        return 16
    elseif t==WEAPON_TYPE_WOOD_LIGHT_STAB then
        return 17
    elseif t==WEAPON_TYPE_WOOD_MEDIUM_STAB then
        return 18
    elseif t==WEAPON_TYPE_CLAW_LIGHT_SLICE then
        return 19
    elseif t==WEAPON_TYPE_CLAW_MEDIUM_SLICE then
        return 20
    elseif t==WEAPON_TYPE_CLAW_HEAVY_SLICE then
        return 21
    elseif t==WEAPON_TYPE_AXE_MEDIUM_CHOP then
        return 22
    elseif t==WEAPON_TYPE_ROCK_HEAVY_BASH then
        return 23
    endif
    return -1
endfunction

function DB_ex_ataque_int takes attacktype t returns integer
    if t==ATTACK_TYPE_NORMAL then
        return 0
    elseif t==ATTACK_TYPE_MELEE then
        return 1
    elseif t==ATTACK_TYPE_PIERCE then
        return 2
    elseif t==ATTACK_TYPE_SIEGE then
        return 3
    elseif t==ATTACK_TYPE_MAGIC then
        return 4
    elseif t==ATTACK_TYPE_CHAOS then
        return 5
    elseif t==ATTACK_TYPE_HERO then
        return 6
    endif
    return -1
endfunction

function EXGetEventDamageData takes integer edd_type returns integer
    if edd_type==0 then
        return 1
    elseif edd_type==1 then
        if BlzGetEventDamageType()==DAMAGE_TYPE_NORMAL then
            return 1
        endif
        return 0
    elseif edd_type==2 then
        if BlzGetEventIsAttack() then
            return 1
        endif
        return 0
    elseif edd_type==3 then
        if BlzGetEventIsAttack() and IsUnitType(GetEventDamageSource(),UNIT_TYPE_RANGED_ATTACKER) then
            return 1
        endif
        return 0
    elseif edd_type==4 then
        return DB_ex_dano_int(BlzGetEventDamageType())
    elseif edd_type==5 then
        return DB_ex_arma_int(BlzGetEventWeaponType())
    elseif edd_type==6 then
        return DB_ex_ataque_int(BlzGetEventAttackType())
    endif
    return 0
endfunction

function EXGetItemDataString takes integer itemcode,integer data_type returns string
    local string s
    if DB_exit_ht!=null and HaveSavedString(DB_exit_ht,itemcode,data_type) then
        return LoadStr(DB_exit_ht,itemcode,data_type)
    endif
    if itemcode==0 then
        return ""
    endif
    if data_type==4 then
        set s=DB_slk_get(DB_TAB_ITEM,itemcode,DB_C_ITEM_NAME)
        if s==null or s=="" then
            set s=GetObjectName(itemcode)
        endif
        return s
    elseif data_type==1 then
        set s=DB_slk_get(DB_TAB_ITEM,itemcode,DB_C_ITEM_ART)
        if s==null or s=="" then
            set s=BlzGetAbilityIcon(itemcode)
        endif
        return s
    elseif data_type==3 then
        set s=DB_slk_get(DB_TAB_ITEM,itemcode,DB_C_ITEM_UBERTIP)
        if s==null or s=="" then
            set s=BlzGetAbilityExtendedTooltip(itemcode,0)
        endif
        return s
    elseif data_type==2 then
        return BlzGetAbilityTooltip(itemcode,0)
    endif
    return ""
endfunction

function EXSetItemDataString takes integer itemcode,integer data_type,string value returns boolean
    call DB_exit_garante()
    call SaveStr(DB_exit_ht,itemcode,data_type,value)
    return true
endfunction

function DB_ex_dado_bonus takes ability abil,integer lv,integer data_type,integer v returns boolean
    if data_type==108 then
        if BlzSetAbilityIntegerLevelField(abil,ABILITY_ILF_ATTACK_BONUS,lv,v) then
            return true
        elseif BlzSetAbilityIntegerLevelField(abil,ABILITY_ILF_DEFENSE_BONUS_IDEF,lv,v) then
            return true
        endif
        return BlzSetAbilityIntegerLevelField(abil,ABILITY_ILF_AGILITY_BONUS,lv,v)
    elseif data_type==109 then
        return BlzSetAbilityIntegerLevelField(abil,ABILITY_ILF_INTELLIGENCE_BONUS,lv,v)
    elseif data_type==110 then
        return BlzSetAbilityIntegerLevelField(abil,ABILITY_ILF_STRENGTH_BONUS_ISTR,lv,v)
    endif
    return false
endfunction

function DB_ex_dado_le takes ability abil,integer lv,integer data_type returns real
    local integer v=0
    local real r=0.0
    if data_type==108 then
        set v=BlzGetAbilityIntegerLevelField(abil,ABILITY_ILF_ATTACK_BONUS,lv)
        if v==0 then
            set v=BlzGetAbilityIntegerLevelField(abil,ABILITY_ILF_DEFENSE_BONUS_IDEF,lv)
        endif
        if v==0 then
            set v=BlzGetAbilityIntegerLevelField(abil,ABILITY_ILF_AGILITY_BONUS,lv)
        endif
        if v==0 then
            set v=BlzGetAbilityIntegerLevelField(abil,ABILITY_ILF_HIT_POINTS_REGENERATED_PER_SECOND,lv)
        endif
        if v!=0 then
            return I2R(v)
        endif
        set r=BlzGetAbilityRealLevelField(abil,ABILITY_RLF_ATTACK_SPEED_INCREASE_ISX1,lv)
        if r==0.0 then
            set r=BlzGetAbilityRealLevelField(abil,ABILITY_RLF_MOVEMENT_SPEED_INCREASE_PERCENT_UAU1,lv)
        endif
        if r==0.0 then
            set r=BlzGetAbilityRealLevelField(abil,ABILITY_RLF_DAMAGE_BONUS_ISR1,lv)
        endif
        return r
    elseif data_type==109 then
        set v=BlzGetAbilityIntegerLevelField(abil,ABILITY_ILF_INTELLIGENCE_BONUS,lv)
        if v!=0 then
            return I2R(v)
        endif
        return BlzGetAbilityRealLevelField(abil,ABILITY_RLF_DAMAGE_REDUCTION_ISR2,lv)
    elseif data_type==110 then
        return I2R(BlzGetAbilityIntegerLevelField(abil,ABILITY_ILF_STRENGTH_BONUS_ISTR,lv))
    endif
    return 0.0
endfunction

//{{KK_SE:KK_VERDE}}
function KK_atributos_verdes takes unit u,integer s,integer a,integer i returns nothing
    local integer id={{KK_VERDE_HAB}}
    local ability h
    if u==null then
        return
    endif
    if GetUnitAbilityLevel(u,id)==0 then
        if s==0 and a==0 and i==0 then
            return
        endif
        call UnitAddAbility(u,id)
        call UnitMakeAbilityPermanent(u,true,id)
    endif
    set h=BlzGetUnitAbility(u,id)
    if h==null then
        return
    endif
    if BlzGetAbilityIntegerLevelField(h,ABILITY_ILF_STRENGTH_BONUS_ISTR,0)==s and BlzGetAbilityIntegerLevelField(h,ABILITY_ILF_AGILITY_BONUS,0)==a and BlzGetAbilityIntegerLevelField(h,ABILITY_ILF_INTELLIGENCE_BONUS,0)==i then
        set h=null
        return
    endif
    call BlzSetAbilityIntegerLevelField(h,ABILITY_ILF_STRENGTH_BONUS_ISTR,1,s)
    call BlzSetAbilityIntegerLevelField(h,ABILITY_ILF_AGILITY_BONUS,1,a)
    call BlzSetAbilityIntegerLevelField(h,ABILITY_ILF_INTELLIGENCE_BONUS,1,i)
    call IncUnitAbilityLevel(u,id)
    call BlzSetAbilityIntegerLevelField(h,ABILITY_ILF_STRENGTH_BONUS_ISTR,0,s)
    call BlzSetAbilityIntegerLevelField(h,ABILITY_ILF_AGILITY_BONUS,0,a)
    call BlzSetAbilityIntegerLevelField(h,ABILITY_ILF_INTELLIGENCE_BONUS,0,i)
    call DecUnitAbilityLevel(u,id)
    set h=null
endfunction

//{{KK_FIMSE:KK_VERDE}}
function EXGetAbilityDataReal takes ability abil,integer level,integer data_type returns real
    local integer lv=level-1
    if abil==null then
        return 0.0
    endif
    if lv<0 then
        set lv=0
    endif
    if data_type==102 then
        return BlzGetAbilityRealLevelField(abil,ABILITY_RLF_DURATION_NORMAL,lv)
    elseif data_type==103 then
        return BlzGetAbilityRealLevelField(abil,ABILITY_RLF_DURATION_HERO,lv)
    elseif data_type==105 then
        return BlzGetAbilityRealLevelField(abil,ABILITY_RLF_COOLDOWN,lv)
    elseif data_type==106 then
        return BlzGetAbilityRealLevelField(abil,ABILITY_RLF_AREA_OF_EFFECT,lv)
    elseif data_type==107 then
        return BlzGetAbilityRealLevelField(abil,ABILITY_RLF_CAST_RANGE,lv)
    endif
    call DB_exab_garante()
    if data_type>=108 and data_type<=110 and not HaveSavedReal(DB_exab_ht,GetHandleId(abil),data_type*100+level) then
        return DB_ex_dado_le(abil,lv,data_type)
    endif
    return LoadReal(DB_exab_ht,GetHandleId(abil),data_type*100+level)
endfunction

function EXSetAbilityDataReal takes ability abil,integer level,integer data_type,real value returns boolean
    local integer lv=level-1
    if abil==null then
        return false
    endif
    if lv<0 then
        set lv=0
    endif
    if data_type==102 then
        return BlzSetAbilityRealLevelField(abil,ABILITY_RLF_DURATION_NORMAL,lv,value)
    elseif data_type==103 then
        return BlzSetAbilityRealLevelField(abil,ABILITY_RLF_DURATION_HERO,lv,value)
    elseif data_type==105 then
        return BlzSetAbilityRealLevelField(abil,ABILITY_RLF_COOLDOWN,lv,value)
    elseif data_type==106 then
        return BlzSetAbilityRealLevelField(abil,ABILITY_RLF_AREA_OF_EFFECT,lv,value)
    elseif data_type==107 then
        return BlzSetAbilityRealLevelField(abil,ABILITY_RLF_CAST_RANGE,lv,value)
    elseif data_type>=108 and data_type<=110 then
        call DB_ex_dado_bonus(abil,lv,data_type,DB_est_piso(value))
    endif
    call DB_exab_garante()
    call SaveReal(DB_exab_ht,GetHandleId(abil),data_type*100+level,value)
    return true
endfunction

function EXGetAbilityDataInteger takes ability abil,integer level,integer data_type returns integer
    local integer lv=level-1
    if abil==null then
        return 0
    endif
    if lv<0 then
        set lv=0
    endif
    if data_type==104 then
        return BlzGetAbilityIntegerLevelField(abil,ABILITY_ILF_MANA_COST,lv)
    endif
    call DB_exab_garante()
    //{{KK_INCLUI:ex_ab_inteiro}}
    if data_type>=108 and data_type<=110 and not HaveSavedInteger(DB_exab_ht,GetHandleId(abil),data_type*100+level) then
        return R2I(DB_ex_dado_le(abil,lv,data_type))
    endif
    return LoadInteger(DB_exab_ht,GetHandleId(abil),data_type*100+level)
endfunction

function EXSetAbilityDataInteger takes ability abil,integer level,integer data_type,integer value returns boolean
    local integer lv=level-1
    if abil==null then
        return false
    endif
    if lv<0 then
        set lv=0
    endif
    if data_type==104 then
        return BlzSetAbilityIntegerLevelField(abil,ABILITY_ILF_MANA_COST,lv,value)
    elseif data_type>=108 and data_type<=110 then
        call DB_ex_dado_bonus(abil,lv,data_type,value)
    endif
    call DB_exab_garante()
    call SaveInteger(DB_exab_ht,GetHandleId(abil),data_type*100+level,value)
    return true
endfunction

function EXGetAbilityDataString takes ability abil,integer level,integer data_type returns string
    local integer lv=level-1
    local integer id
    if abil==null then
        return ""
    endif
    if lv<0 then
        set lv=0
    endif
    call DB_exab_garante()
    if HaveSavedString(DB_exab_ht,GetHandleId(abil),data_type*100+level) then
        return LoadStr(DB_exab_ht,GetHandleId(abil),data_type*100+level)
    endif
    set id=DB_ex_abil_id(abil)
    if id==0 then
        return ""
    endif
    if data_type==203 then
        return GetObjectName(id)
    elseif data_type==204 then
        return BlzGetAbilityIcon(id)
    elseif data_type==215 then
        return BlzGetAbilityTooltip(id,lv)
    elseif data_type==218 then
        return BlzGetAbilityExtendedTooltip(id,lv)
    elseif data_type==214 then
        return BlzGetAbilityResearchTooltip(id,lv)
    elseif data_type==217 then
        return BlzGetAbilityResearchExtendedTooltip(id,lv)
    elseif data_type==216 then
        return BlzGetAbilityActivatedTooltip(id,lv)
    elseif data_type==219 then
        return BlzGetAbilityActivatedExtendedTooltip(id,lv)
    elseif data_type==220 then
        return BlzGetAbilityActivatedIcon(id)
    endif
    return ""
endfunction

function EXSetAbilityDataString takes ability abil,integer level,integer data_type,string value returns boolean
    local integer lv=level-1
    local integer id
    if abil==null then
        return false
    endif
    if lv<0 then
        set lv=0
    endif
    set id=DB_ex_abil_id(abil)
    //{{KK_SE:KK_EX_INSTANCIA}}
    if data_type==204 then
        call BlzSetAbilityStringLevelField(abil, ABILITY_SLF_ICON_NORMAL, lv, value)
    elseif data_type==215 then
        call BlzSetAbilityStringLevelField(abil, ABILITY_SLF_TOOLTIP_NORMAL, lv, value)
    elseif data_type==218 then
        call BlzSetAbilityStringLevelField(abil, ABILITY_SLF_TOOLTIP_NORMAL_EXTENDED, lv, value)
    endif
    //{{KK_FIMSE:KK_EX_INSTANCIA}}
    if id!=0 then
        if data_type==204 then
            call BlzSetAbilityIcon(id,value)
            return true
        elseif data_type==215 then
            call BlzSetAbilityTooltip(id,value,lv)
            return true
        elseif data_type==218 then
            call BlzSetAbilityExtendedTooltip(id,value,lv)
            return true
        elseif data_type==214 then
            call BlzSetAbilityResearchTooltip(id,value,lv)
            return true
        elseif data_type==217 then
            call BlzSetAbilityResearchExtendedTooltip(id,value,lv)
            return true
        elseif data_type==216 then
            call BlzSetAbilityActivatedTooltip(id,value,lv)
            return true
        elseif data_type==219 then
            call BlzSetAbilityActivatedExtendedTooltip(id,value,lv)
            return true
        elseif data_type==220 then
            call BlzSetAbilityActivatedIcon(id,value)
            return true
        endif
    endif
    call DB_exab_garante()
    call SaveStr(DB_exab_ht,GetHandleId(abil),data_type*100+level,value)
    return true
endfunction

function EXGetAbilityState takes ability abil,integer state_type returns real
    local unit dono
    local integer id
    local integer lv
    local real r=0.0
    local real pct
    local real total
    if state_type!=1 then
        return 0.0
    endif
    set dono=DB_ex_abil_dono(abil)
    if dono!=null then
        set id=DB_ex_abil_id(abil)
        if id!=0 then
            set r=BlzGetUnitAbilityCooldownRemaining(dono,id)
            if r<=0.0 then
                set r=DB_ex_cd_resta(dono,id)
            endif
            if r<=0.0 then
                set pct=BlzGetUnitAbilityCooldownPercent(dono,id)
                if pct>0.0 then
                    set lv=GetUnitAbilityLevel(dono,id)-1
                    if lv<0 then
                        set lv=0
                    endif
                    set total=BlzGetUnitAbilityCooldown(dono,id,lv)
                    if total<=0.0 then
                        set total=BlzGetAbilityCooldown(id,lv)
                    endif
                    if total>0.0 then
                        set r=pct*total/100.0
                    endif
                endif
            endif
        endif
    endif
    set dono=null
    return r
endfunction

function EXSetAbilityState takes ability abil,integer state_type,real value returns boolean
    local unit dono
    local integer id
    local integer h
    local boolean ok=false
    if state_type!=1 then
        return false
    endif
    set dono=DB_ex_abil_dono(abil)
    if dono!=null then
        set id=DB_ex_abil_id(abil)
        if id!=0 then
            set h=-GetHandleId(dono)
            if value>0.0 then
                if BlzGetUnitAbilityCooldownRemaining(dono,id)>0.0 or DB_ex_cd_resta(dono,id)>0.0 then
                    call BlzSetUnitAbilityCooldownRemaining(dono,id,value)
                else
                    call BlzStartUnitAbilityCooldown(dono,id,value)
                endif
                if DB_exab_ht!=null and DB_ui_relogio!=null then
                    call SaveReal(DB_exab_ht, h, id, TimerGetElapsed(DB_ui_relogio)+value)
                endif
            else
                call BlzEndUnitAbilityCooldown(dono,id)
                if DB_exab_ht!=null then
                    call RemoveSavedReal(DB_exab_ht, h, id)
                endif
            endif
            set ok=true
        endif
    endif
    set dono=null
    return ok
endfunction

function DB_morph_chaos takes integer alvo returns integer
    //{{KK_INCLUI:morph_chaos}}
    return 0
endfunction

function DB_morph_skin takes unit u,integer alvo returns nothing
    local string art=null
    local real vel=0.0
    local real arco=0.0
    local boolean dist=IsUnitType(u,UNIT_TYPE_HERO) and IsUnitType(u,UNIT_TYPE_RANGED_ATTACKER)
    //{{KK_SE:KK_MORFO_ESTADO}}
    local boolean heroi=IsUnitType(u,UNIT_TYPE_HERO)
    //{{KK_FIMSE:KK_MORFO_ESTADO}}
    if dist then
        set art=BlzGetUnitWeaponStringField(u,UNIT_WEAPON_SF_ATTACK_PROJECTILE_ART,0)
        set vel=BlzGetUnitWeaponRealField(u,UNIT_WEAPON_RF_ATTACK_PROJECTILE_SPEED,0)
        set arco=BlzGetUnitWeaponRealField(u,UNIT_WEAPON_RF_ATTACK_PROJECTILE_ARC,0)
    endif
    //{{KK_SE:KK_MORFO_ESTADO}}
    if heroi then
        call DB_morfo_anuncia(u)
    endif
    //{{KK_FIMSE:KK_MORFO_ESTADO}}
    call BlzSetUnitSkin(u,alvo)
    if dist then
        if art!=null and art!="" then
            call BlzSetUnitWeaponStringField(u,UNIT_WEAPON_SF_ATTACK_PROJECTILE_ART,0,art)
        endif
        if vel>0.0 then
            call BlzSetUnitWeaponRealField(u,UNIT_WEAPON_RF_ATTACK_PROJECTILE_SPEED,0,vel)
        endif
        if arco>0.0 then
            call BlzSetUnitWeaponRealField(u,UNIT_WEAPON_RF_ATTACK_PROJECTILE_ARC,0,arco)
        endif
    endif
    //{{KK_SE:KK_MORFO_ESTADO}}
    if heroi then
        call DB_morfo_skin_volta(u)
    endif
    //{{KK_FIMSE:KK_MORFO_ESTADO}}
    set art=null
endfunction

function DB_morph_solta takes unit u returns boolean
    if DB_pausa_ht!=null and HaveSavedInteger(DB_pausa_ht,GetHandleId(u),0) then
        if LoadInteger(DB_pausa_ht,GetHandleId(u),0)==GetUnitTypeId(u) then
            call BlzPauseUnitEx(u, false)
            return true
        endif
    endif
    return false
endfunction

function DB_morph_repausa takes unit u,boolean pausada returns nothing
    if pausada then
        call SaveInteger(DB_pausa_ht,GetHandleId(u),0,GetUnitTypeId(u))
        call BlzPauseUnitEx(u, true)
    endif
endfunction

hashtable DB_morph_ht=null
constant integer DB_MORPH_MAX=32
constant integer DB_MP_ALVO=1
constant integer DB_MP_VELHO=2
constant integer DB_MP_CHAOS=3
constant integer DB_MP_TIQ=4
constant integer DB_MP_TOTAL=5
constant integer DB_MP_PAUSOU=6
constant integer DB_MP_VIDA=7
constant integer DB_MP_MANA=8
constant integer DB_MP_INV=9
constant integer DB_MP_T0=10
constant integer DB_MP_NREP=11
constant integer DB_MP_MANTEM=12
constant integer DB_MP_REP=100
constant integer DB_MORPH_HABS=120
constant integer DB_MP_LIVRO=400
unit array DB_morph_pu
integer DB_morph_pn=0
timer DB_morph_tmr=null
timer DB_morph_t0=null
trigger DB_morph_pegou_trg=null
unit DB_morph_pegou_u=null
boolean DB_morph_mantem=false

function DB_morph_pendente takes unit u returns boolean
    if u==null or DB_morph_pn==0 then
        return false
    endif
    return HaveSavedInteger(DB_morph_ht,GetHandleId(u),DB_MP_ALVO)
endfunction

function DB_morph_observa takes unit u,integer h returns nothing
    call SaveReal(DB_morph_ht,h,DB_MP_VIDA,GetUnitState(u,UNIT_STATE_LIFE))
    call SaveReal(DB_morph_ht,h,DB_MP_MANA,GetUnitState(u,UNIT_STATE_MANA))
    call SaveBoolean(DB_morph_ht,h,DB_MP_INV,BlzIsUnitInvulnerable(u))
endfunction

function DB_morph_habs takes unit u,integer h,boolean marca returns nothing
    local integer i=0
    local integer n=0
    local integer id
    local integer chaos=LoadInteger(DB_morph_ht,h,DB_MP_CHAOS)
    local boolean todas=LoadBoolean(DB_morph_ht,h,DB_MP_MANTEM)
    local ability a
    loop
        set a=BlzGetUnitAbilityByIndex(u,i)
        exitwhen a==null or i>=200
        set id=BlzGetAbilityId(a)
        if marca then
            call SaveBoolean(DB_morph_ht,h,id,true)
            if todas and id!='Amov' and id!='Aatk' and id!='AHer' and id!='ARal' then
                call UnitMakeAbilityPermanent(u,true,id)
            endif
        elseif id!=chaos and id!=0 and n<DB_MORPH_HABS then
            if (todas and id!='Amov' and id!='Aatk' and id!='AHer' and id!='ARal') or not LoadBoolean(DB_morph_ht,h,id) then
                if todas then
                    call UnitMakeAbilityPermanent(u,true,id)
                endif
                call SaveInteger(DB_morph_ht,h,DB_MP_REP+2*n,id)
                call SaveInteger(DB_morph_ht,h,DB_MP_REP+2*n+1,GetUnitAbilityLevel(u,id))
                if BlzGetAbilityIntegerLevelField(a,ABILITY_ILF_MAXIMUM_SPELLS,0)>0 or BlzGetAbilityStringLevelField(a,ABILITY_SLF_SPELL_LIST,0)!="" then
                    call SaveBoolean(DB_morph_ht,h,DB_MP_LIVRO+n,true)
                endif
                set n=n+1
            endif
        endif
        set i=i+1
    endloop
    if not marca then
        call SaveInteger(DB_morph_ht,h,DB_MP_NREP,n)
    endif
    set a=null
endfunction

function DB_morph_tira takes integer i returns nothing
    set DB_morph_pn=DB_morph_pn-1
    set DB_morph_pu[i]=DB_morph_pu[DB_morph_pn]
    set DB_morph_pu[DB_morph_pn]=null
    if DB_morph_pn==0 then
        call PauseTimer(DB_morph_tmr)
    endif
endfunction

function DB_morph_indice takes unit u returns integer
    local integer i=DB_morph_pn-1
    loop
        exitwhen i<0
        if DB_morph_pu[i]==u then
            return i
        endif
        set i=i-1
    endloop
    return -1
endfunction

function DB_morph_pega takes unit u,integer h returns nothing
    local integer velho=LoadInteger(DB_morph_ht,h,DB_MP_VELHO)
    local integer alvo=LoadInteger(DB_morph_ht,h,DB_MP_ALVO)
    local integer chaos=LoadInteger(DB_morph_ht,h,DB_MP_CHAOS)
    local real vida=LoadReal(DB_morph_ht,h,DB_MP_VIDA)
    local real mana=LoadReal(DB_morph_ht,h,DB_MP_MANA)
    local integer n=LoadInteger(DB_morph_ht,h,DB_MP_NREP)
    local integer k=0
    local integer id
    local integer lv
    local real m
    if GetUnitAbilityLevel(u,chaos)>0 then
        call UnitRemoveAbility(u,chaos)
        if GetUnitTypeId(u)!=alvo then
            call UnitAddAbility(u,chaos)
        endif
    endif
    if DB_pausa_ht!=null then
        if HaveSavedInteger(DB_pausa_ht,h,0) and LoadInteger(DB_pausa_ht,h,0)==velho then
            call SaveInteger(DB_pausa_ht,h,0,alvo)
        endif
    endif
    //{{KK_SE:KK_MORFO_ESTADO}}
    call DB_morfo_confere(u)
    //{{KK_FIMSE:KK_MORFO_ESTADO}}
    call DB_est_diario_repete(u)
    loop
        exitwhen k>=n
        if LoadBoolean(DB_morph_ht,h,DB_MP_LIVRO+k) then
            set id=LoadInteger(DB_morph_ht,h,DB_MP_REP+2*k)
            set lv=LoadInteger(DB_morph_ht,h,DB_MP_REP+2*k+1)
            if GetUnitAbilityLevel(u,id)==0 then
                if UnitAddAbility(u,id) and lv>1 then
                    call SetUnitAbilityLevel(u,id,lv)
                endif
            endif
        endif
        set k=k+1
    endloop
    set k=0
    loop
        exitwhen k>=n
        set id=LoadInteger(DB_morph_ht,h,DB_MP_REP+2*k)
        set lv=LoadInteger(DB_morph_ht,h,DB_MP_REP+2*k+1)
        if GetUnitAbilityLevel(u,id)==0 then
            if UnitAddAbility(u,id) and lv>1 then
                call SetUnitAbilityLevel(u,id,lv)
            endif
        elseif lv>1 and GetUnitAbilityLevel(u,id)<lv then
            call SetUnitAbilityLevel(u,id,lv)
        endif
        set k=k+1
    endloop
    if LoadBoolean(DB_morph_ht,h,DB_MP_INV) and not BlzIsUnitInvulnerable(u) then
        call SetUnitInvulnerable(u,true)
    endif
    set m=GetUnitState(u,UNIT_STATE_MAX_LIFE)
    if vida>0.405 then
        if vida<m then
            call SetUnitState(u,UNIT_STATE_LIFE,vida)
        else
            call SetUnitState(u,UNIT_STATE_LIFE,m)
        endif
    endif
    set m=GetUnitState(u,UNIT_STATE_MAX_MANA)
    if mana>0.0 then
        if mana<m then
            call SetUnitState(u,UNIT_STATE_MANA,mana)
        else
            call SetUnitState(u,UNIT_STATE_MANA,m)
        endif
    endif
    if LoadBoolean(DB_morph_ht,h,DB_MP_PAUSOU) then
        call PauseUnit(u,true)
    endif
    call DB_mov_aplica(u)
    call FlushChildHashtable(DB_morph_ht,h)
    if DB_morph_pegou_trg!=null then
        set DB_morph_pegou_u=u
        call TriggerEvaluate(DB_morph_pegou_trg)
        set DB_morph_pegou_u=null
    endif
endfunction

function DB_morph_larga takes unit u,integer h returns nothing
    local integer chaos=LoadInteger(DB_morph_ht,h,DB_MP_CHAOS)
    if GetUnitAbilityLevel(u,chaos)>0 then
        call UnitRemoveAbility(u,chaos)
    endif
    if LoadBoolean(DB_morph_ht,h,DB_MP_PAUSOU) then
        call PauseUnit(u,true)
    endif
    call DB_est_diario_desliga(u)
    call FlushChildHashtable(DB_morph_ht,h)
endfunction

function DB_morph_retrato takes nothing returns nothing
    local integer i=DB_morph_pn-1
    local unit u
    local integer h
    loop
        exitwhen i<0
        set u=DB_morph_pu[i]
        set h=GetHandleId(u)
        if HaveSavedInteger(DB_morph_ht,h,DB_MP_ALVO) and not LoadBoolean(DB_morph_ht,h,DB_MP_T0) then
            if GetUnitTypeId(u)==LoadInteger(DB_morph_ht,h,DB_MP_VELHO) then
                call SaveBoolean(DB_morph_ht,h,DB_MP_T0,true)
                call DB_morph_habs(u,h,false)
                call DB_morph_observa(u,h)
            endif
        endif
        set i=i-1
    endloop
    set u=null
endfunction

function DB_morph_tique takes nothing returns nothing
    local integer i=DB_morph_pn-1
    local unit u
    local integer h
    local integer t
    local integer alvo
    loop
        exitwhen i<0
        set u=DB_morph_pu[i]
        set h=GetHandleId(u)
        set t=GetUnitTypeId(u)
        if t==0 or not HaveSavedInteger(DB_morph_ht,h,DB_MP_ALVO) then
            call DB_est_diario_desliga(u)
            call FlushChildHashtable(DB_morph_ht,h)
            call DB_morph_tira(i)
        else
            set alvo=LoadInteger(DB_morph_ht,h,DB_MP_ALVO)
            if t==alvo then
                call DB_morph_pega(u,h)
                call DB_morph_tira(i)
            elseif t!=LoadInteger(DB_morph_ht,h,DB_MP_VELHO) then
                call DB_morph_larga(u,h)
                call DB_morph_tira(i)
            elseif LoadInteger(DB_morph_ht,h,DB_MP_TIQ)<=0 or LoadInteger(DB_morph_ht,h,DB_MP_TOTAL)<=0 then
                call DB_morph_larga(u,h)
                call DB_morph_tira(i)
                call DB_morph_skin(u,alvo)
            else
                call DB_morph_observa(u,h)
                if not IsUnitPaused(u) then
                    call SaveInteger(DB_morph_ht,h,DB_MP_TIQ,LoadInteger(DB_morph_ht,h,DB_MP_TIQ)-1)
                endif
                call SaveInteger(DB_morph_ht,h,DB_MP_TOTAL,LoadInteger(DB_morph_ht,h,DB_MP_TOTAL)-1)
            endif
        endif
        set i=i-1
    endloop
    set u=null
endfunction

function DB_morph takes unit u,integer alvo returns nothing
    local integer chaos
    local real vida
    local real mana
    local real m
    local boolean pausada
    local boolean pausou
    local integer h
    local integer i
    if u==null or alvo==0 then
        return
    endif
    set h=GetHandleId(u)
    if DB_morph_pendente(u) then
        set i=DB_morph_indice(u)
        if GetUnitTypeId(u)==LoadInteger(DB_morph_ht,h,DB_MP_ALVO) then
            call DB_morph_pega(u,h)
        elseif alvo==LoadInteger(DB_morph_ht,h,DB_MP_ALVO) then
            return
        else
            call DB_morph_larga(u,h)
        endif
        if i>=0 then
            call DB_morph_tira(i)
        endif
    endif
    if GetUnitTypeId(u)==alvo then
        if BlzGetUnitSkin(u)!=alvo then
            call BlzSetUnitSkin(u,alvo)
        endif
        return
    endif
    set chaos=DB_morph_chaos(alvo)
    if chaos!=0 and DB_morph_pn>=DB_MORPH_MAX then
        set chaos=0
    endif
    if chaos!=0 then
        set vida=GetUnitState(u,UNIT_STATE_LIFE)
        set mana=GetUnitState(u,UNIT_STATE_MANA)
        //{{KK_SE:KK_MORFO_ESTADO}}
        if IsUnitType(u,UNIT_TYPE_HERO) then
            call DB_morfo_anuncia(u)
        endif
        //{{KK_FIMSE:KK_MORFO_ESTADO}}
        if DB_morph_ht==null then
            set DB_morph_ht=InitHashtable()
        endif
        call FlushChildHashtable(DB_morph_ht,h)
        call SaveInteger(DB_morph_ht,h,DB_MP_CHAOS,chaos)
        call SaveBoolean(DB_morph_ht,h,DB_MP_MANTEM,DB_morph_mantem)
        call DB_morph_habs(u,h,true)
        set pausada=DB_morph_solta(u)
        set pausou=false
        if IsUnitPaused(u) then
            call PauseUnit(u,false)
            set pausou=not IsUnitPaused(u)
        endif
        call UnitAddAbility(u,chaos)
        if GetUnitTypeId(u)==alvo then
            call FlushChildHashtable(DB_morph_ht,h)
            if pausou then
                call PauseUnit(u,true)
            endif
            call UnitRemoveAbility(u,chaos)
            if GetUnitTypeId(u)!=alvo then
                call UnitAddAbility(u,chaos)
            endif
            call DB_morph_repausa(u, pausada)
            //{{KK_SE:KK_MORFO_ESTADO}}
            call DB_morfo_confere(u)
            //{{KK_FIMSE:KK_MORFO_ESTADO}}
            set m=GetUnitState(u,UNIT_STATE_MAX_LIFE)
            if vida>0.405 then
                if vida<m then
                    call SetUnitState(u,UNIT_STATE_LIFE,vida)
                else
                    call SetUnitState(u,UNIT_STATE_LIFE,m)
                endif
            endif
            set m=GetUnitState(u,UNIT_STATE_MAX_MANA)
            if mana>0.0 then
                if mana<m then
                    call SetUnitState(u,UNIT_STATE_MANA,mana)
                else
                    call SetUnitState(u,UNIT_STATE_MANA,m)
                endif
            endif
            call DB_mov_aplica(u)
            return
        endif
        call DB_morph_repausa(u, pausada)
        call SaveInteger(DB_morph_ht,h,DB_MP_ALVO,alvo)
        call SaveInteger(DB_morph_ht,h,DB_MP_VELHO,GetUnitTypeId(u))
        call SaveInteger(DB_morph_ht,h,DB_MP_TIQ,200)
        call SaveInteger(DB_morph_ht,h,DB_MP_TOTAL,3000)
        call SaveBoolean(DB_morph_ht,h,DB_MP_PAUSOU,pausou)
        call DB_morph_observa(u,h)
        call DB_est_diario_liga(u)
        set DB_morph_pu[DB_morph_pn]=u
        set DB_morph_pn=DB_morph_pn+1
        if DB_morph_tmr==null then
            set DB_morph_tmr=CreateTimer()
            set DB_morph_t0=CreateTimer()
        endif
        if DB_morph_pn==1 then
            call TimerStart(DB_morph_tmr,0.01,true,function DB_morph_tique)
        endif
        call TimerStart(DB_morph_t0,0.0,false,function DB_morph_retrato)
        return
    endif
    call DB_morph_skin(u,alvo)
endfunction

function EXSetAbilityAEmeDataA takes ability abil,integer unitid returns boolean
    local unit dono
    if abil==null then
        return false
    endif
    call DB_exab_garante()
    call SaveInteger(DB_exab_ht,GetHandleId(abil),2,unitid)
    set dono=DB_ex_abil_dono(abil)
    if dono!=null then
        call DB_morph(dono,unitid)
        set dono=null
    endif
    return true
endfunction

function DzSetUnitName takes unit whichUnit,string name returns nothing
    if whichUnit==null then
        return
    endif
    if name==null or name=="" then
        return
    endif
    call BlzSetUnitName(whichUnit, name)
endfunction

function DzSetUnitProperName takes unit whichUnit,string name returns nothing
    if whichUnit==null then
        return
    endif
    if name==null or name=="" then
        return
    endif
    call BlzSetHeroProperName(whichUnit, name)
endfunction

function DzUnitFindAbility takes unit whichUnit,integer abilcode returns ability
    local ability a
    if whichUnit==null then
        return null
    endif
    set a=BlzGetUnitAbility(whichUnit, abilcode)
    if a!=null then
        call DB_exab_garante()
        call SaveUnitHandle(DB_exab_ht,GetHandleId(a),0,whichUnit)
        call SaveInteger(DB_exab_ht,GetHandleId(a),1,abilcode)
    endif
    return a
endfunction

// @bug) does not accumulate.
function DzAbilitySetEnable takes ability whichAbility,boolean enable,boolean hideUI returns nothing
    local unit u
    local integer id
    if whichAbility==null then
        return
    endif
    call DB_exab_garante()
    set u=LoadUnitHandle(DB_exab_ht,GetHandleId(whichAbility),0)
    set id=LoadInteger(DB_exab_ht,GetHandleId(whichAbility),1)
    if u!=null and id!=0 then
        call BlzUnitDisableAbility(u,id,not enable,hideUI)
    endif
    set u=null
endfunction

hashtable DB_abpos_ht=InitHashtable()

function DzSetUnitAbilityButtonPos takes unit whichUnit,integer abilcode,integer x,integer y returns boolean
    local ability a
    local integer h
    local integer k
    if whichUnit==null then
        return false
    endif
    set a=BlzGetUnitAbility(whichUnit,abilcode)
    if a==null then
        return false
    endif
    set h=GetHandleId(a)
    set k=GetHandleId(whichUnit)
    if x<0 or x>3 or y<0 or y>2 then
        if LoadInteger(DB_abpos_ht,k,abilcode)!=h then
            call SaveInteger(DB_abpos_ht,k,abilcode,h)
            call BlzUnitHideAbility(whichUnit,abilcode,true)
        endif
    elseif LoadInteger(DB_abpos_ht,k,abilcode)==h then
        call RemoveSavedInteger(DB_abpos_ht,k,abilcode)
        call BlzUnitHideAbility(whichUnit,abilcode,false)
    endif
    set a=null
    return true
endfunction

function DzSetUnitAbilityUpdate takes unit whichUnit,integer abilcode returns boolean
    return whichUnit!=null
endfunction

function DzGetSelectedLeaderUnit takes nothing returns unit
    if DB_sel_g==null then
        return null
    endif
    call GroupClear(DB_sel_g)
    call GroupEnumUnitsSelected(DB_sel_g, GetLocalPlayer(), null)
    set DB_sel_u=FirstOfGroup(DB_sel_g)
    call GroupClear(DB_sel_g)
    return DB_sel_u
endfunction

hashtable DB_mod_ht=null
boolean DB_mod_ok=false
unit array DB_mod_u
effect array DB_mod_e
integer DB_mod_n=0
timer DB_mod_tmr=null
constant integer DB_MOD_MAX=8000

function DB_mod_sem_ext takes string f returns string
    local integer n=StringLength(f)
    local string ext
    if n>4 then
        set ext=StringCase(SubString(f,n-4,n),false)
        if ext==".mdx" or ext==".mdl" then
            return SubString(f,0,n-4)
        endif
    endif
    return f
endfunction

function DB_mod_indexa takes nothing returns nothing
    local integer i=0
    local string f
    local integer k
    set DB_mod_ok=true
    if DB_mod_ht==null then
        set DB_mod_ht=InitHashtable()
    endif
    call SLK_U_FILE(0)
    loop
        exitwhen i>=SLK_U_FILE_N
        set f=DB_mod_sem_ext(SLK_U_FILE_v[i])
        if f!=null and f!="" then
            set k=StringHash(f)
            if not HaveSavedInteger(DB_mod_ht,0,k) or (SLK_U_FILE_k[i]>=0x7A000000 and SLK_U_FILE_k[i]<0x7A610000) then
                call SaveInteger(DB_mod_ht,0,k,SLK_U_FILE_k[i])
            endif
        endif
        set i=i+1
    endloop
endfunction

function DB_mod_tipo takes string path returns integer
    local integer k
    if not DB_mod_ok then
        call DB_mod_indexa()
    endif
    set k=StringHash(DB_mod_sem_ext(path))
    if HaveSavedInteger(DB_mod_ht,0,k) then
        return LoadInteger(DB_mod_ht,0,k)
    endif
    return 0
endfunction

function DB_mod_tira takes integer i returns nothing
    call RemoveSavedInteger(DB_mod_ht,1,GetHandleId(DB_mod_u[i]))
    set DB_mod_n=DB_mod_n-1
    if i<DB_mod_n then
        set DB_mod_u[i]=DB_mod_u[DB_mod_n]
        set DB_mod_e[i]=DB_mod_e[DB_mod_n]
        call SaveInteger(DB_mod_ht,1,GetHandleId(DB_mod_u[i]),i+1)
    endif
    set DB_mod_u[DB_mod_n]=null
    set DB_mod_e[DB_mod_n]=null
endfunction

function DB_mod_solta takes unit u returns nothing
    local integer i
    if DB_mod_ht==null or DB_mod_n==0 then
        return
    endif
    if not HaveSavedInteger(DB_mod_ht,1,GetHandleId(u)) then
        return
    endif
    set i=LoadInteger(DB_mod_ht,1,GetHandleId(u))-1
    call DestroyEffect(DB_mod_e[i])
    call DB_mod_tira(i)
endfunction

function DB_mod_varre takes nothing returns nothing
    local integer i=DB_mod_n-1
    loop
        exitwhen i<0
        if GetUnitTypeId(DB_mod_u[i])==0 or GetWidgetLife(DB_mod_u[i])<=0.405 then
            call DestroyEffect(DB_mod_e[i])
            call DB_mod_tira(i)
        endif
        set i=i-1
    endloop
    if DB_mod_n==0 then
        call PauseTimer(DB_mod_tmr)
    endif
endfunction

function DB_mod_pendura takes unit u,string path returns nothing
    local effect e
    if DB_mod_n>=DB_MOD_MAX then
        return
    endif
    //{{KK_SE:KK_FX_LOCAL}}
    set path=KK_fx_m(path)
    //{{KK_FIMSE:KK_FX_LOCAL}}
    set e=AddSpecialEffectTarget(path,u,"origin")
    if e==null then
        return
    endif
    set DB_mod_u[DB_mod_n]=u
    set DB_mod_e[DB_mod_n]=e
    set DB_mod_n=DB_mod_n+1
    call SaveInteger(DB_mod_ht,1,GetHandleId(u),DB_mod_n)
    if DB_mod_tmr==null then
        set DB_mod_tmr=CreateTimer()
    endif
    if DB_mod_n==1 then
        call TimerStart(DB_mod_tmr,0.10,true,function DB_mod_varre)
    endif
    set e=null
endfunction

//{{KK_SE:KK_MOD_ESCONDE_BASE}}
function DB_mod_esconde_base takes unit u returns nothing
    local real s
    if BlzGetUnitSkin(u)=={{KK_MOD_TIPO_VAZIO}} then
        return
    endif
    set s=BlzGetUnitRealField(u,UNIT_RF_SCALING_VALUE)
    call BlzSetUnitSkin(u,{{KK_MOD_TIPO_VAZIO}})
    call SetUnitScale(u,s,s,s)
endfunction

//{{KK_FIMSE:KK_MOD_ESCONDE_BASE}}
function DzSetUnitModel takes unit whichUnit,string path returns nothing
    local integer t
    if whichUnit==null or path==null then
        return
    endif
    if not DB_mod_ok then
        call DB_mod_indexa()
    endif
    call DB_mod_solta(whichUnit)
    if path=="" then
        return
    endif
    set t=DB_mod_tipo(path)
    if t!=0 and t!=GetUnitTypeId(whichUnit) and StringHash(DB_mod_sem_ext(SLK_U_FILE(GetUnitTypeId(whichUnit))))==StringHash(DB_mod_sem_ext(path)) then
        set t=GetUnitTypeId(whichUnit)
    endif
    if t!=0 then
        call BlzSetUnitSkin(whichUnit,t)
        //{{KK_SE:KK_FX_LOCAL}}
        call KK_fx_unidade(whichUnit)
        //{{KK_FIMSE:KK_FX_LOCAL}}
        return
    endif
    if GetUnitAbilityLevel(whichUnit,'Aloc')<=0 then
        return
    endif
    //{{KK_SE:KK_MOD_ESCONDE_BASE}}
    call DB_mod_esconde_base(whichUnit)
    //{{KK_FIMSE:KK_MOD_ESCONDE_BASE}}
    call DB_mod_pendura(whichUnit,path)
endfunction
