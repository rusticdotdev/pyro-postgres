use zero_postgres::protocol::backend::{
    ErrorResponse, NoticeResponse, NotificationResponse, ParameterDescription, ParameterStatus,
    ReadyForQuery, msg_type,
};
use zero_postgres::protocol::frontend::{write_describe_statement, write_parse, write_sync};
use zero_postgres::protocol::types::Oid;
use zero_postgres::state::{Action, AsyncMessage, StateMachine};
use zero_postgres::{BufferSet, ConnContext, Error, Result};

pub struct ParamOidsStateMachine {
    started: bool,
    pub param_oids: Vec<Oid>,
}

impl ParamOidsStateMachine {
    pub fn new(buffer_set: &mut BufferSet, query: &str) -> Result<Self> {
        buffer_set.write_buffer.clear();
        write_parse(&mut buffer_set.write_buffer, "", query, &[])?;
        write_describe_statement(&mut buffer_set.write_buffer, "")?;
        write_sync(&mut buffer_set.write_buffer);
        Ok(Self {
            started: false,
            param_oids: Vec::new(),
        })
    }
}

impl StateMachine for ParamOidsStateMachine {
    fn step(&mut self, buffer_set: &mut BufferSet, _context: &ConnContext) -> Result<Action> {
        if !self.started {
            self.started = true;
            return Ok(Action::WriteAndReadMessage);
        }
        let payload = &buffer_set.read_buffer;
        match buffer_set.type_byte {
            msg_type::NOTICE_RESPONSE => Ok(Action::HandleAsyncMessageAndReadMessage(
                AsyncMessage::Notice(NoticeResponse::parse(payload)?.0),
            )),
            msg_type::NOTIFICATION_RESPONSE => {
                let notification = NotificationResponse::parse(payload)?;
                Ok(Action::HandleAsyncMessageAndReadMessage(
                    AsyncMessage::Notification {
                        pid: notification.pid,
                        channel: notification.channel.to_string(),
                        payload: notification.payload.to_string(),
                    },
                ))
            }
            msg_type::PARAMETER_STATUS => {
                let status = ParameterStatus::parse(payload)?;
                Ok(Action::HandleAsyncMessageAndReadMessage(
                    AsyncMessage::ParameterChanged {
                        name: status.name.to_string(),
                        value: status.value.to_string(),
                    },
                ))
            }
            msg_type::ERROR_RESPONSE => {
                let error = ErrorResponse::parse(payload)?.into_error();
                match error.is_connection_broken() {
                    true => Err(error),
                    false => Ok(Action::NonFatalError(error)),
                }
            }
            msg_type::PARAMETER_DESCRIPTION => {
                self.param_oids = ParameterDescription::parse(payload)?.oids().to_vec();
                Ok(Action::ReadMessage)
            }
            msg_type::PARSE_COMPLETE | msg_type::ROW_DESCRIPTION | msg_type::NO_DATA => {
                Ok(Action::ReadMessage)
            }
            msg_type::READY_FOR_QUERY => Ok(Action::ReadyForQuery(
                ReadyForQuery::parse(payload)?.transaction_status()?,
            )),
            type_byte => Err(Error::ProtocolBug(format!(
                "Unexpected message in parameter describe: '{}'",
                type_byte as char
            ))),
        }
    }
}
