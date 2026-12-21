-- SPDX-License-Identifier: AGPL-3.0-only
-- 2026-12-21. Metsa lab Lua adaptation of ReadableMesh::Gpu / Capture
-- Copyright (C) 2026 Lazarites, Cabbird SpecialDormOutfit 1.2.1.
-- Only this runtime display's 187 reference vertices are decoded. No file output.
local M={}
local empty,int,vertex={}, {'System.Int32'},{'UnityEngine.Rendering.VertexAttribute'}
local array,types={'System.Array'},{'System.Type','System.Int32'}
local region={'System.Byte[]','System.Int32','System.Int32'}
local width={[0]=4,2,1,1,2,2,1,1,2,2,4,4}
local function sample(blob,pos,f)
 if f==0 then return (string.unpack('<f',blob,pos)) end
 if f==1 then
  local h=string.unpack('<I2',blob,pos)
  local sign=h>=32768 and -1 or 1
  local exp,frac=(h>>10)&31,h&1023
  assert(exp~=31,'非有限半精度属性')
  return sign*(exp==0 and frac*2^-24 or (1+frac/1024)*2^(exp-15))
 end
 if f==2 then return blob:byte(pos)/255 end
 if f==3 then return math.max(-1,string.unpack('<i1',blob,pos)/127) end
 if f==4 then return string.unpack('<I2',blob,pos)/65535 end
 if f==5 then return math.max(-1,string.unpack('<i2',blob,pos)/32767) end
 error('不支持的顶点布局')
end
local alphabet='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/'
local symbols={}
for i=1,#alphabet do symbols[alphabet:byte(i)]=i-1 end
local function decode(s,n)
 assert(#s==((n+2)//3)*4,'顶点片段长度变化')
 local chunks={}
 for i=1,#s,4 do
  local a,b,c,d=s:byte(i,i+3)
  local tail=i+3==#s and n%3 or 0
  assert(symbols[a] and symbols[b] and ((tail==1 and c==61) or (tail~=1 and symbols[c]))
   and ((tail~=0 and d==61) or (tail==0 and symbols[d])),'顶点片段编码无效')
  local bits=(symbols[a]<<18)|(symbols[b]<<12)|((symbols[c] or 0)<<6)|(symbols[d] or 0)
  chunks[#chunks+1]=string.char(bits>>16,(bits>>8)&255,bits&255)
 end
 return table.concat(chunks):sub(1,n)
end
local function descriptors(invoke,mesh,ids)
 assert(invoke(mesh,'get_vertexCount',empty)==14787 and #ids==187,'几何规格不符')
 local streams,points,blocks={},{},{}
 for _,id in ipairs(ids) do
  local last=blocks[#blocks]
  assert(math.type(id)=='integer' and id>=0 and id<14787 and (not last or last.hi<id),'来源点越界或重复')
  if not last or id-last.hi>12 or id-last.lo>=96 then
   last={lo=id,indices={}}
   blocks[#blocks+1]=last
  end
  last.hi=id
  last.indices[#last.indices+1]=id
  points[id]={}
 end
 for attr=0,3 do
  assert(invoke(mesh,'HasVertexAttribute',vertex,attr),'缺少必要的渲染通道')
  local dim=invoke(mesh,'GetVertexAttributeDimension',vertex,attr)
  local fmt=invoke(mesh,'GetVertexAttributeFormat',vertex,attr)
  local stream=invoke(mesh,'GetVertexAttributeStream',vertex,attr)
  local offset=invoke(mesh,'GetVertexAttributeOffset',vertex,attr)
  local stride=invoke(mesh,'GetVertexBufferStride',int,stream)
  assert(stream>=0 and stream<8 and fmt>=0 and fmt<=5 and offset>=0 and stride<=256 and
     dim==(attr<2 and 3 or 4) and offset+dim*width[fmt]<=stride,'通道格式不匹配')
  local group=streams[stream] or {stride=stride}
  assert(group.stride==stride,'步幅已变')
  for _,prior in ipairs(group) do
   assert(offset+dim*width[fmt]<=prior.offset or prior.offset+prior.dim*width[prior.fmt]<=offset,'顶点通道重叠')
  end
  streams[stream]=group
  group[#group+1]={base=({1,4,7,11})[attr+1],dim=dim,fmt=fmt,offset=offset}
 end
 return streams,points,blocks
end
local function readStream(g,mesh,stream,stride)
 local invoke=g.invoke
 local len=14787*stride
 local data=assert(invoke(g.find('System','Array'),'CreateInstance',types,g.reflection_type(g.find('System','Byte')),len))
 local buffer=assert(invoke(mesh,'GetVertexBuffer',int,stream),'显示模型无顶点缓冲')
 -- A checkpoint can cancel this coroutine. Never yield with a buffer held.
 local ok,err=pcall(function()
  local n=invoke(buffer,'get_count',empty)
  local s=invoke(buffer,'get_stride',empty)
  assert(n>0 and s>0 and n<=len and s<=len and n*s==len,'顶点缓冲大小已变')
  invoke(buffer,'GetData',array,data)
 end)
 invoke(buffer,'Dispose',empty)
 if not ok then error(err,0) end
 return data
end
local function unpackStream(g,stream,group,blocks,points)
 local convert=assert(g.find('System','Convert'))
 for _,block in ipairs(blocks) do
  local n=(block.hi-block.lo+1)*group.stride
  local blob=decode(g.invoke(convert,'ToBase64String',region,stream,block.lo*group.stride,n),n)
  for _,id in ipairs(block.indices) do
   local p=points[id]
   for _,d in ipairs(group) do
    local offset=(id-block.lo)*group.stride+d.offset+1
    for j=0,d.dim-1 do
     local val=sample(blob,offset+j*width[d.fmt],d.fmt)
     assert(val==val and math.abs(val)<100,'非法顶点数值')
     p[d.base+j]=val
    end
   end
  end
 end
end
function M.anchors(ctx,S,mesh,ids,checkpoint)
 local g=ctx.game
 local ok,streams,points,blocks=pcall(descriptors,g.invoke,mesh,ids)
 if not ok then return nil,'顶点通道不可用 '..tostring(streams):sub(1,112) end
 for i,group in pairs(streams) do
  local loaded,bytes=pcall(readStream,g,mesh,i,group.stride)
  if not loaded then return nil,'只读顶点缓冲不可用 '..tostring(bytes):sub(1,112) end
  checkpoint()
  local decoded,why=pcall(unpackStream,g,bytes,group,blocks,points)
  if not decoded then return nil,'顶点片段未通过核对 '..tostring(why):sub(1,112) end
 end
 return points
end
return M
