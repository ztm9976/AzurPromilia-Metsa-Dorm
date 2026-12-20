-- Pure affine math, row-major input, column-vector action. No engine handles.
-- Input |coefficient| <= 1e5, linear column lengths in [1e-5,1e5].
-- Relative |position| per axis <= 1e3; |scale| in [1e-4,1e4].
-- Reject cosine shear > 0.005. For reflections we use a negative X scale.
local O={}
local abs,sqrt=math.abs,math.sqrt
local function check(ok,msg) if not ok then error(msg,0) end end
local function dot(a,b) return a[1]*b[1]+a[2]*b[2]+a[3]*b[3] end
local function cross(a,b)
 return {a[2]*b[3]-a[3]*b[2],a[3]*b[1]-a[1]*b[3],a[1]*b[2]-a[2]*b[1]}
end
local function scale(a,s) return {a[1]*s,a[2]*s,a[3]*s} end
local function len(a) return sqrt(dot(a,a)) end
local function col(m,i) return {m[i],m[i+4],m[i+8]} end
local function checkMatrix(m)
 check(type(m)=='table' and #m==16,'绑定矩阵不完整')
 for i=1,16 do
  check(type(m[i])=='number' and m[i]>=-1e5 and m[i]<=1e5,'绑定矩阵数值越界')
 end
 check(abs(m[13])<=1e-6 and abs(m[14])<=1e-6 and abs(m[15])<=1e-6 and abs(m[16]-1)<=1e-6,'非仿射绑定矩阵')
 local a,b,c=col(m,1),col(m,2),col(m,3)
 local x,y,z=len(a),len(b),len(c)
 check(math.min(x,y,z)>=1e-5 and math.max(x,y,z)<=1e5,'绑定轴长度越界')
 local d=dot(a,cross(b,c))
 check(abs(d)>1e-5*x*y*z,'绑定矩阵退化')
 return a,b,c,d
end
function O.parse(text)
 check(type(text)=='string' and #text>0 and #text<=1024,'绑定矩阵文本异常')
 local m={}
 -- The runtime writes whitespace-separated F7 values; some offline reports
 -- use a single CSV line. Only fall back to CSV for exactly 15 separators.
 local n=0
 for _ in text:gmatch('%S+') do n=n+1 end
 if n~=16 and select(2,text:gsub(',',''))==15 then text=text:gsub(',',' ') end
 for token in text:gmatch('%S+') do
  check(not token:find('[^%d%+%-%.eE,]'),'绑定矩阵格式异常')
  local value=tonumber((token:gsub(',','.')))
  check(value~=nil and #m<16,'绑定矩阵格式异常')
  m[#m+1]=value+0.0
 end
 checkMatrix(m)
 return m
end
local function inverseRows(m)
 local a,b,c,d=checkMatrix(m)
 return scale(cross(b,c),1/d),scale(cross(c,a),1/d),scale(cross(a,b),1/d)
end
function O.origin(m)
 local a,b,c=inverseRows(m)
 local t=col(m,4)
 local pos={-dot(a,t),-dot(b,t),-dot(c,t)}
 for i=1,3 do check(abs(pos[i])<=1e5,'绑定原点越界') end
 return pos
end
local function quaternion(a,b,c)
 -- Columns a,b,c are an orthonormal right-handed basis.
 local x,y,z,w
 local trace=a[1]+b[2]+c[3]
 if trace>0 then
  local t=2*sqrt(1+trace)
  x,y,z,w=(b[3]-c[2])/t,(c[1]-a[3])/t,(a[2]-b[1])/t,t/4
 elseif a[1]>=b[2] and a[1]>=c[3] then
  local t=2*sqrt(1+a[1]-b[2]-c[3])
  x,y,z,w=t/4,(a[2]+b[1])/t,(a[3]+c[1])/t,(b[3]-c[2])/t
 elseif b[2]>=c[3] then
  local t=2*sqrt(1-a[1]+b[2]-c[3])
  x,y,z,w=(a[2]+b[1])/t,t/4,(b[3]+c[2])/t,(c[1]-a[3])/t
 else
  local t=2*sqrt(1-a[1]-b[2]+c[3])
  x,y,z,w=(a[3]+c[1])/t,(b[3]+c[2])/t,t/4,(a[2]-b[1])/t
 end
 local norm=sqrt(x*x+y*y+z*z+w*w)
 check(norm>=1e-8,'旋转基退化')
 if w<0 then norm=-norm end
 return {x/norm,y/norm,z/norm,w/norm}
end
function O.relative(anchor,bone)
 checkMatrix(anchor)
 local r,s,t=inverseRows(bone)
 local function product(i)
  local x,y,z=r[i],s[i],t[i]
  return {anchor[1]*x+anchor[2]*y+anchor[3]*z,
          anchor[5]*x+anchor[6]*y+anchor[7]*z,
          anchor[9]*x+anchor[10]*y+anchor[11]*z}
 end
 local a,b,c=product(1),product(2),product(3)
 -- Translation of A * inverse(B) is A.t - (A.linear * inverse(B.linear)) * B.t.
 local p=col(anchor,4)
 for i=1,3 do
  p[i]=p[i]-(a[i]*bone[4]+b[i]*bone[8]+c[i]*bone[12])
  check(abs(p[i])<=1000,'关节偏移过大')
 end
 local x,y,z=len(a),len(b),len(c)
 check(math.min(x,y,z)>=1e-4 and math.max(x,y,z)<=1e4,'相对缩放越界')
 if dot(a,cross(b,c))<0 then x=-x end
 a,b,c=scale(a,1/x),scale(b,1/y),scale(c,1/z)
 check(math.max(abs(dot(a,b)),abs(dot(a,c)),abs(dot(b,c)))<=.005,'相对剪切过大')
 -- Keep the first axis and remove only the small residual shear.
 local normal=cross(a,b)
 c=scale(normal,1/len(normal))
 b=cross(c,a)
 return {p=p,q=quaternion(a,b,c),s={x,y,z}}
end
return O
