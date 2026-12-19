/** Keep guild name, identity and role from the same public account snapshot.
 * A newer explicit empty/unknown role must not revive an older leader badge. */
export function cantinaGuildFields(...sources){
 const source=sources.find(row=>row&&Object.hasOwn(row,'guildId'));
 if(source)return {guild:source.guild||'',guildId:source.guildId||'',guildMemberLevel:Number.isInteger(source.guildMemberLevel)?source.guildMemberLevel:null,guildKnown:Object.hasOwn(source,'guild')};
 const named=sources.find(row=>row&&Object.hasOwn(row,'guild'));
 return {guild:named?.guild||'',guildId:'',guildMemberLevel:null,guildKnown:Boolean(named)};
}
export function isCantinaGuildLeader(account){return Boolean(typeof account?.guildId==='string'&&account.guildId.trim()&&typeof account.guild==='string'&&account.guild.trim()&&account.guildMemberLevel===4);}
